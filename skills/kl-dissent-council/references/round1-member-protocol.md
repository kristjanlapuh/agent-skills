# Round 1 Member Protocol (Blind Waves of 3)

Load this file during **Phase 1** only.

## 1. Execution Mechanics

- Launch members in **sequential waves of 3** (`A1-A3`, then `B1-B3`, and for `full`: `C1-C3`, then `D1-D3`). Waiting for each wave of 3 keeps execution manageable and easy to monitor.
- Each member **must run in a fresh, isolated context** with zero access to other members' reports, `.audit/council-*/reports/`, or the coordinator's private hypotheses.
- **File permissions:** Read-only across the project. Write **only** to the single assigned report path `<council-dir>/reports/<ID>_<slug>.md`.
- **Runtime mapping:**
  - **Claude Code:** launch isolated subagents (Task/Agent tool) with write access scoped to the assigned report file and the default/inherited model.
  - **OpenAI Codex / Cursor / Windsurf:** spawn native isolated subagents with a fresh context and single-file write scope.
  - **Google Antigravity:** define one dedicated subagent type via `define_subagent` (`EnableWriteTools: true` strictly scoped to the assigned report file) and invoke each member via `invoke_subagent` (`Model: "inherit"`, never `/boost`).

## 2. Anti-Paranoia Calibration Rubric

Councils fail when every persona marks every annoyance as existential. Enforce these three exact tags on every finding (one tag per finding line/heading, **never** inside prose examples unless inside a fenced code block):

- **`[P0_HARD_BLOCKER]`** - Concrete legal illegality, unrecoverable financial/personal liability, data loss, catastrophic methodological invalidity, or hard launch impossibility. Do **not** use for stylistic preferences or minor edge cases. Must cite evidence (file path + line, calculation, or verified legal/regulatory source).
- **`[P1_OWNER_TRADEOFF]`** - Real strategic, reputational, cost, UX, or business risk where reasonable owners may accept the risk consciously with mitigations or monitoring. Always state the mitigation option AND the consequence of accepting the risk.
- **`[P2_IMPROVEMENT]`** - High-value optimization, clarity improvement, or defensive polish that does not block launch.

## 3. Live Web Verification Mandate

Every persona reviewing statutes, tax/labor law, data protection, licensing, platform policies, API limits, or market pricing **must verify current primary sources live via web search** (official statute databases, `EUR-Lex`, `CURIA`, regulator guidance, vendor pricing/ToS pages, open datasets).

- Record the exact verification date and source URL next to each claim.
- Never extrapolate or invent statute numbers, court citations, prices, or license clauses from memory.
- If a source is inaccessible (paywall, login, `HTTP 401/403/429`, anti-bot gate) or a fact depends on the user's private accounts/databases/contracts, mark that line **`[UNVERIFIED]`** and move on - never bypass access controls.

## 4. Blind Member Prompt Skeleton

Adapt the bracketed fields for each member:

```text
You are council member [<ID>] - [<Specific Role Title>] in a blind adversarial review.
Your assigned tension stance: [<Builder/Advocate | Regulator/Purist | Hostile Adversary/Skeptic>].
Applicable jurisdiction / regulatory frame: [<Jurisdiction>].
Output language: [<User's Language>] (keep machine tags verbatim: GO, CONDITIONAL_GO, NO_GO, P0_HARD_BLOCKER, P1_OWNER_TRADEOFF, P2_IMPROVEMENT, [UNVERIFIED]).

STRICT RULES:
1. BLINDNESS: You are independent. Do NOT read any files inside `<council-dir>/reports/` or look for other council members' outputs.
2. READ-ONLY: Do NOT modify any project file. Write ONLY ONE file: `<council-dir>/reports/<ID>_<slug>.md`.
3. EVIDENCE & LIVE VERIFICATION: Ground technical/project claims in exact file paths and line numbers. Verify time-sensitive laws, taxes, regulations, licenses, and pricing live via web search against official primary sources, citing URLs and capture date.
4. UNCERTAINTY: Tag anything you cannot verify directly (private dashboards, live DB contents, signed contracts, inaccessible sources) with `[UNVERIFIED]`.
5. CALIBRATION: Do NOT inflate preferences into P0s. Use `[P0_HARD_BLOCKER]` strictly for illegal, catastrophic, or impossible blockers; use `[P1_OWNER_TRADEOFF]` for real risks the owner may consciously accept; use `[P2_IMPROVEMENT]` for polish.
6. Stay faithfully in your assigned persona - attack or defend from that exact lens without softening your verdict to please the user.

PROJECT INPUTS TO INSPECT:
[<Exact list of project paths, docs, or brief>]

REQUIRED REPORT STRUCTURE (`<council-dir>/reports/<ID>_<slug>.md`):
<!-- COUNCIL_META
id: <ID>
cluster: <A|B|C|D>
role: <Specific Role Title>
stance: <Builder|Regulator|Adversary>
verdict: <GO|CONDITIONAL_GO|NO_GO>
-->

> Simulation note: Independent review by simulated specialist persona `<ID>`. Not licensed professional advice.

# <ID> - <Specific Role Title>

## 1. Verdict & Core Thesis
State `GO`, `CONDITIONAL_GO`, or `NO_GO` and your 3-5 sentence core argument.

## 2. Findings
List concrete findings using numbered headings with exactly one tag each:
### F1. [P0_HARD_BLOCKER] <Title>
- Evidence (path:line / verified URL + date): ...
- Concrete failure scenario: ...
- Minimum viable fix: ...

### F2. [P1_OWNER_TRADEOFF] <Title>
- Evidence: ...
- Consequence if accepted vs. mitigation: ...

### F3. [P2_IMPROVEMENT] <Title>
- ...

## 3. Non-Negotiable Red Lines & Likely Trade-Offs
List 1-3 lines you would refuse to concede in Round 2, and 1-2 concessions you would accept if another specialist proves a bigger risk.

## 4. `[UNVERIFIED]` Items
List every private, inaccessible, or uncertain fact using `[UNVERIFIED]` on its own bullet line.

## 5. Sources Checked Live
Bullet list of URLs and verification dates (or "None required for this role").
```

After writing the file, reply to the coordinator in 2-4 concise sentences with your `verdict`, counts of `P0`/`P1`/`P2`, and your single sharpest finding.

## 5. Fallback When Isolated Subagents Are Unavailable

If the current agent runtime cannot spawn isolated subagents:

1. **Stop immediately** - do not simulate Round 1 members inside one conversation.
2. Write one standalone, self-contained prompt file per member inside `<council-dir>/manual_prompts/<ID>_prompt.md` using the skeleton above.
3. Instruct the user to open each prompt in a separate fresh chat session, save each output into `<council-dir>/reports/<ID>_<slug>.md`, and then re-invoke the skill at Phase 2 (`aggregate_council.py`) to run deterministic aggregation and cross-examination.
