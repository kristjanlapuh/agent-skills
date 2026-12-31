# Round 2 Cross-Examination & Final Synthesis Protocol

Load this file during **Phases 3 and 4** only.

## 1. Extracting Sharpest Conflicts (3-6 Disputes)

Read the `aggregate_council.py` output and scan Round 1 reports for **genuine structural conflicts** - situations where blindly applying Member X's recommendation breaks Member Y's constraint or creates a new risk. Typical patterns:

- **Remove vs. Keep:** e.g., Adversary demands deleting pre-moderation/logging/telemetry; Regulator proves deletion triggers an immediate privacy/safety fine.
- **Transparency vs. Liability/PR:** e.g., Journalist demands a loud public notice; PR/Litigator warns it triggers defamation claims or Streisand amplification.
- **Strict Compliance vs. Viability:** e.g., Purist demands expensive validation/entity/hardware redesign; Builder shows a phased zero-budget or MVP gate that removes immediate risk without killing the project.
- **Cross-domain Discovery Chain:** e.g., Forensics member spots a hidden email, header, or metadata leak; Opposing Counsel immediately realizes it is the strongest legal attack vector.

Ignore cosmetic disagreements or points where all members already agree. Pick **3-4 conflicts** for `mini` and **4-6 conflicts** for `full`.

## 2. Rebuttal Prompt Template (Targeted Round 2)

Re-engage **only** the 2-3 members directly involved in each conflict (by messaging their existing Round 1 subagent session when your runtime supports persistent subagent threads - for example `send_message` in Antigravity - or launching a fresh rebuttal turn seeded strictly with the disputed excerpts). Do not dump all 12 full reports into every turn.

```text
ROUND 2 CROSS-EXAMINATION - DISPUTE #<N>: <Short Title>

You previously submitted `<ID>` (`verdict: <...>`). Below are the exact opposing positions from other blind council members on a shared conflict:

- [<OPPONENT_1_ID> - <Role>]: <Verbatim excerpt + evidence>
- [<OPPONENT_2_ID> - <Role>]: <Verbatim excerpt + evidence>

Respond concisely (max 250 words) in [<User's Language>]:
1. **Concession:** What specific part of the opposing argument is undeniably right?
2. **Defense / Hard Red Line:** What risk do they underestimate or what line remains non-negotiable from your specialty?
3. **Minimum Enforceable Compromise:** Propose ONE concrete rule, sequence, or design change that satisfies both constraints (or state clearly why the owner must choose between Option A and Option B).
```

## 3. Template for `R2_cross_examination.md`

Save at `<council-dir>/R2_cross_examination.md`:

```markdown
> Simulation notice: Simulated cross-examination between AI specialist personas. Not licensed professional advice.

# Round 2 Cross-Examination Log

**Date:** <YYYY-MM-DD>
**Participants engaged in Round 2:** <comma-separated IDs>

## Dispute #1 - <Title> (`<ID1>` vs. `<ID2>` [vs. `<ID3>`])

### Initial Clash (Round 1)
- **<ID1>:** ...
- **<ID2>:** ...

### Rebuttals (Round 2)
- **<ID1>:** ...
- **<ID2>:** ...

### Binding Council Resolution
- **Decision:** <Concrete rule / phased solution / explicit Owner Choice A vs. B>
- **Rejected alternative(s):** <Why rejected>
- **Verification / owner action:** <How this becomes enforceable>
```

## 4. Template for `00_SYNTHESIS_AND_PLAN.md`

Save at `<council-dir>/00_SYNTHESIS_AND_PLAN.md` (always in the user's language, keeping machine tags verbatim):

```markdown
> **Disclaimer:** Simulated multi-persona adversarial review (`kl-dissent-council`). This is not licensed legal, tax, medical, accounting, or financial advice. Verify high-stakes decisions with qualified professionals.

# Council Synthesis & Action Plan - <Topic>

- **Date:** <YYYY-MM-DD>
- **Depth:** `<mini|full>` (<N> blind members + Round 2 cross-examination)
- **Jurisdiction:** <Country / Regulatory Frame>
- **Mode:** `<interactive|autonomous>`
- **Boundary:** Strictly read-only toward project files (all outputs under `.audit/.../`)

## 1. Executive Verdict

> **OVERALL VERDICT: `GO` | `CONDITIONAL_GO` | `NO_GO`**
> One concise paragraph explaining whether to proceed and the exact non-negotiable conditions.

### Round 1 Tally (from `aggregate_council.py`)
<Paste Markdown matrix and verdict totals verbatim from `aggregate_council.py`>

## 2. Resolved Disputes (Round 2 Cross-Examination)

Summarize every binding resolution from [R2_cross_examination.md](R2_cross_examination.md) in numbered form. Flag any unresolved conflict explicitly as **Owner Decision Required**.

## 3. `P0_HARD_BLOCKER` - Must Resolve Before Proceeding

Deduplicated list of genuine existential/legal/technical blockers across the council. Include which members converged on each item (e.g., `8/12 members`), evidence, and the exact fix.

## 4. `P1_OWNER_TRADEOFF` - Conscious Owner Risk Decisions

Deduplicated table of legitimate risks that are **not** automatic hard blockers - present **Risk | Option A (Safer) | Option B (Leaner/Faster) | Owner Decision** so the user avoids over-conservative paralysis.

## 5. `P2_IMPROVEMENT` - Optional Polish

Short bullet list of worthwhile improvements that can follow later.

## 6. `[UNVERIFIED]` - Check Manually Before Acting

Consolidate every item extracted by `aggregate_council.py` into a clean checklist of private facts, live account states, contracts, or blocked sources the user must verify directly.

## 7. Proposed ADRs & Actionable `PATCH_LIST`

### ADR Proposals
| ID | Decision | Rationale | Rejected Alternatives | Revisit Trigger |
| :--- | :--- | :--- | :--- | :--- |
| `ADR-01` | ... | ... | ... | ... |

### Ordered Action / Patch List (for User or Main Coding Agent)
1. **Before Launch / Cutover (P0):** concrete file paths, copy edits, configs, or administrative steps.
2. **Short-Term Follow-Up (Phase 2 / P1):** concrete improvements with target milestones.

## 8. File Index
List `manifest.json`, `summary.json`, `R2_cross_examination.md`, and every member report in `reports/`.
```

## 5. Closing Hygiene

After writing `00_SYNTHESIS_AND_PLAN.md`, re-run:

```bash
python "<skill-dir>/scripts/aggregate_council.py" --dir "<council-dir>" --write-summary
```

Confirm `has_round2_log: true` and `has_synthesis: true` in `summary.json`.
