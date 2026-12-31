# kl-dissent-council

A project-agnostic, two-round blind adversarial specialist council for any AI agent runtime supporting **isolated subagents** and the open [`SKILL.md`](https://agentskills.io/) format (with Python `3.10+`).

Use `kl-dissent-council` *before* writing code or committing to major decisions - product launches, legal/regulatory exposure, pricing and business models, ownership transitions, whitepapers and research methodology, hardware/IoT products, or architecture migrations.

> For adversarial security testing of executable code, APIs, IaC, or live deployments, use a dedicated Red/Blue code audit skill (`kl-red-blue-audit`) instead.

## Design Principles

`kl-dissent-council` keeps seven readable files under a single folder using only the Python `3.10+` standard library, with no external packages and no hidden cloud backends. Instructions and scripts are written in international English, while the agent responds, names council folders, and writes reports, cross-examination logs, ADRs, and syntheses in whatever language you use.

## Disclaimer - Use at Your Own Risk

Use this skill, its templates, and its scripts strictly at your own risk, without warranty of any kind. Every council output is a **simulated multi-persona adversarial review**, not licensed legal, tax, medical, accounting, or financial advice. Always verify high-stakes findings with qualified professionals and review every item listed under `[UNVERIFIED]` before acting.

## Requirements

- **Isolated subagents (mandatory):** Claude Code, OpenAI Codex, Cursor, Windsurf, Google Antigravity, or other runtimes with isolated subagents. Single-context roleplay inside one chat window is explicitly unsupported because shared history destroys blind independence and creates false consensus. If your runtime lacks isolated subagents, the skill stops and emits standalone prompt files in `manual_prompts/` for separate manual sessions.
- **Python `3.10+`:** helper scripts use only the Python standard library (zero external packages).

## Key Features

- **User's language automatically:** instructions, templates, and scripts are written in international English; member reports, cross-examination logs, ADRs, and syntheses follow your language automatically.
- **Zero external dependencies:** `init_council.py` and `aggregate_council.py` rely only on the Python `3.10+` standard library.
- **Context-light progressive disclosure layout:** the core workflow and hard gates sit in a compact `SKILL.md`, while archetype conflict matrices, Round 1 templates, and Round 2 synthesis templates live in `references/` and are loaded only when needed.
- **Blind waves + mandatory Round 2 cross-examination:** every 3-persona cluster pairs a *Builder/Advocate*, a *Regulator/Purist/Methodologist*, and a *Hostile Adversary/Skeptic*. Members report blindly in sequential waves of 3; Round 2 re-engages only the conflicting profiles to negotiate enforceable compromises.
- **Jurisdiction-grounded and live-verified:** never silently defaults to US law. Legal, tax, labor, and regulatory personas bind to the project's real jurisdiction and verify statutes and policies live against official primary sources.
- **Anti-paranoia calibration:** strictly separates `P0_HARD_BLOCKER` (illegal/catastrophic/impossible) from `P1_OWNER_TRADEOFF` (conscious business/risk trade-off) and `P2_IMPROVEMENT`, plus a deterministic `[UNVERIFIED]` checklist for private facts agents cannot inspect directly.
- **Strictly read-only toward your project:** writes only inside `.audit/council-<YYYY-MM-DD>-<slug>/` and checks `.gitignore`/`.dockerignore` coverage before writing.

## Depth Modes & Project Archetypes

| Depth | Members | Structure | Typical Use |
| :--- | :---: | :--- | :--- |
| `mini` | `6` | 2 waves of 3 + Round 2 cross-examination | Focused decisions, new features, pricing changes, drafts |
| `full` *(default)* | `12` | 4 waves of 3 + Round 2 cross-examination | Launches, ownership transitions, whitepapers, legal/regulatory reviews |

Built-in conflict-axis templates in `references/conflict-axes.md` (loaded on demand in Phase 0):

1. **SaaS / AI Product Launch**
2. **Open-Source Project Launch**
3. **Business Model, Pricing, Partnership, or Ownership Transition**
4. **Media, Research, Whitepaper, or Public Initiative**
5. **Hardware / IoT / Physical Product**
6. **Major Architecture Decision or System Migration**

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-dissent-council
```

### One-Prompt Agent Install (Any `SKILL.md` Agent with Isolated Subagents)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime with isolated subagents) and paste:

```text
Install the kl-dissent-council skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-dissent-council):
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-dissent-council/ (SKILL.md, README.md, references/, and scripts/) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using). Remove the temporary folder afterward.
3. Run read-only checks:
   - python "<SKILLS_DIR>/kl-dissent-council/scripts/init_council.py" --help
   - python "<SKILLS_DIR>/kl-dissent-council/scripts/aggregate_council.py" --help
4. Confirm the installed path and show me how to run my first council review.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-dissent-council/` into your agent's skills directory (`<SKILLS_DIR>/kl-dissent-council/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).

## Running Helper Scripts

```bash
# Initialize a council folder under .audit/ and verify .gitignore coverage
python "<SKILLS_DIR>/kl-dissent-council/scripts/init_council.py" \
  --topic "SaaS Pricing Launch" \
  --depth full \
  --jurisdiction "EU / <country>" \
  --members-file members.json \
  --ensure-gitignore

# Deterministically verify completeness, tally verdicts & tags, and collect [UNVERIFIED] items
python "<SKILLS_DIR>/kl-dissent-council/scripts/aggregate_council.py" \
  --dir ".audit/council-2026-12-29-saas-pricing-launch" \
  --format markdown \
  --write-summary
```

## Usage Examples

- `/kl-dissent-council full` - *"Review our SaaS launch plan and pricing in `docs/launch_plan.md` for EU B2B customers."*
- `/kl-dissent-council mini` - *"Stress-test migrating from a monolith to separate worker services before we start refactoring."*
- `/goal /kl-dissent-council full autonomous` - *"Run an autonomous 12-member council on our whitepaper methodology and deliver the final synthesis and ADR proposals."*

## Directory Layout

```text
skills/kl-dissent-council/
├── SKILL.md
├── README.md
├── references/
│   ├── conflict-axes.md
│   ├── round1-member-protocol.md
│   └── round2-cross-exam.md
└── scripts/
    ├── init_council.py
    └── aggregate_council.py
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
