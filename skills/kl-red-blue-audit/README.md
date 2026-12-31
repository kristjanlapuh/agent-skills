# kl-red-blue-audit

A tech-agnostic, **strictly read-only** adversarial security and reliability audit skill for any AI agent runtime supporting **isolated subagents** and the open [`SKILL.md`](https://agentskills.io/) format (with Python `3.10+`).

`kl-red-blue-audit` inspects executable projects (backend APIs, full-stack web apps, BaaS rules, AI agents/RAG/MCP servers, CLIs, SDKs, Docker, CI/CD, and IaC), proves real bugs with executable PoCs and optional live loopback testing, and hands a structured remediation list to your main coding agent - without ever editing production code itself.

> For pre-code strategy, design, legal/regulatory exposure, pricing, whitepapers, or architecture trade-off reviews, use **`kl-dissent-council`** instead.

## Design Principles

`kl-red-blue-audit` separates **auditing** from **coding**. Every finding is backed by an executable Proof-of-Concept or cleanly rejected as `FALSE_POSITIVE` / `THEORETICAL`. Your main coding agent decides for each item whether to implement a fix with a permanent regression test or document a reasoned `WAIVED_BY_DESIGN` exception - and a fresh Cold Reviewer can still flag weak waivers as `DISPUTED_WAIVER`.

## Disclaimer - Use at Your Own Risk

Use this skill, its templates, and its scripts strictly at your own risk, without warranty of any kind. Never run attacks, PoCs, or sandbox runners against live production systems or third-party targets without explicit authorization. Always review every proposed fix, waiver, and `Accepted Risks` entry independently before shipping software.

## Requirements

- **Isolated subagents (mandatory):** Claude Code, OpenAI Codex, Cursor, Windsurf, Google Antigravity, or other runtimes with isolated subagents. Single-context Red+Blue roleplay inside one chat window is explicitly unsupported because shared history causes anchoring bias and weakens detection. If your runtime lacks isolated subagents, the skill stops and emits standalone prompts in `.audit/manual_prompts/`.
- **Python `3.10+`:** helper scripts use only the Python standard library (zero external packages).

## Key Features

- **Strictly read-only toward your repository:** never modifies production source code or configs; writes exclusively inside `.audit/` and checks `.gitignore`/`.dockerignore` coverage first.
- **Tech-agnostic Scope Architect (Agent 0):** detects stacks, local tooling, and `env_gaps` (`gcc` missing for Go `-race`, `docker` unavailable locally, etc.) before writing tailored attack surfaces and 5-10 hard invariants in `.audit/scope_and_invariants.md`.
- **Anti-anchoring triple check:** pairs contextual **Red** with **Blind Red** (zero access to `.audit/` or prior scope), then verifies every claim with **Blue PoCs** (white-box tests run in a temp `git worktree`, keeping the working tree spotless).
- **Optional deterministic Live Sandbox (`audit --live`):** runs a zero-LLM runner against a local loopback instance with mock upstreams, scans logs and read-only SQLite databases for leaked `CANARY_*` strings (`scan_canaries.py`), and triages failures into `REAL_BUG` vs. `HARNESS_ARTIFACT`.
- **Waiver governance & Cold Review (`re-audit`):** tracks `WAIVED_BY_DESIGN` decisions in `.audit/waivers.md`, flags weak waivers as `DISPUTED_WAIVER`, and keeps every `Critical`/`High` waiver visible under **Accepted Risks Requiring Owner Confirmation**.
- **User's language automatically:** instructions and scripts are in international English; reports, handoffs, and summaries follow your language automatically.

## Audit Modes & Stack Coverage

| Mode | What Runs | Primary Outputs |
| :--- | :--- | :--- |
| `audit` *(default)* | Phase 0 (`init_audit.py` + Scope Architect) -> Round 1 (Red + Blind Red -> Blue PoC) -> `audit_summary.py` | `scope_and_invariants.md`, `round-01/blue_rebuttal.md`, `summary.json`, `HANDOFF_REMEDIATION.md` |
| `audit --live` | Everything in `audit` + Live Red cases + zero-LLM loopback runner + `scan_canaries.py` + Live Blue Triage | Adds `live/red_cases.jsonl`, `live/blue_triage.md`, canary scan report |
| `re-audit` | Prior PoC re-run + Red diff re-attack on fixes/waivers + fresh Cold Reviewer + updated summary | `round-0N/blue_rebuttal.md`, `cold_review.md`, `PASS` / `PASS_WITH_OWNER_CONFIRMATION` / `HOLD_FOR_FIXES` |

Built-in attack-surface checklists in `references/scope-and-surfaces.md` (loaded on demand in Phase 0):

1. **Backend API / Router / Billing / Multi-Tenant Services**
2. **Full-Stack Web App / BaaS (Auth, RLS, IDOR, XSS/CSP, Uploads)**
3. **AI Agent / RAG / MCP Server / LLM Applications**
4. **CLI Tools / Desktop Apps / SDKs / Libraries**
5. **Infrastructure / Docker / CI-CD / IaC**

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-red-blue-audit
```

### One-Prompt Agent Install (Any `SKILL.md` Agent with Isolated Subagents)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime with isolated subagents) and paste:

```text
Install the kl-red-blue-audit skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-red-blue-audit):
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-red-blue-audit/ (SKILL.md, README.md, references/, and scripts/) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using). Remove the temporary folder afterward.
3. Run read-only checks:
   - python "<SKILLS_DIR>/kl-red-blue-audit/scripts/init_audit.py" --help
   - python "<SKILLS_DIR>/kl-red-blue-audit/scripts/scan_canaries.py" --help
   - python "<SKILLS_DIR>/kl-red-blue-audit/scripts/audit_summary.py" --help
4. Confirm the installed path and show me how to run my first read-only audit.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-red-blue-audit/` into your agent's skills directory (`<SKILLS_DIR>/kl-red-blue-audit/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).

## Running Helper Scripts

```bash
# Detect stack, tools, env_gaps, git baseline, and initialize .audit/ safely
python "<SKILLS_DIR>/kl-red-blue-audit/scripts/init_audit.py" \
  --repo-root . --live --ensure-gitignore

# Scan logs, stdout/stderr, and read-only SQLite databases for leaked canaries
python "<SKILLS_DIR>/kl-red-blue-audit/scripts/scan_canaries.py" \
  --paths ".audit/live/outputs" --format markdown --fail-on-leak

# Deterministically aggregate findings, waivers, disputed waivers, and handoff list
python "<SKILLS_DIR>/kl-red-blue-audit/scripts/audit_summary.py" \
  --audit-dir .audit --format markdown --write-summary --write-handoff
```

## Usage Examples

- `/kl-red-blue-audit audit` - *"Audit this repository before our first public release and hand me a verified remediation list."*
- `/kl-red-blue-audit audit --live` - *"Run the full static audit plus a local loopback sandbox with canary leak scanning against mock upstreams."*
- `/kl-red-blue-audit re-audit` - *"I fixed the Round 1 findings and logged two `WAIVED_BY_DESIGN` items in `.audit/waivers.md` - re-attack the diff and run Cold Review."*

## Directory Layout

```text
skills/kl-red-blue-audit/
├── SKILL.md
├── README.md
├── references/
│   ├── scope-and-surfaces.md
│   ├── red-blue-protocol.md
│   ├── live-sandbox-protocol.md
│   └── reaudit-and-waivers.md
└── scripts/
    ├── init_audit.py
    ├── scan_canaries.py
    └── audit_summary.py
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
