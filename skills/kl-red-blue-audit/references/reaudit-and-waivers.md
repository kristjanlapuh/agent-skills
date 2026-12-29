# Re-Audit Loop, `BY_DESIGN` Waivers & Cold Review

Load this file when initializing `.audit/waivers.md` or running **`re-audit`**.

## 1. Separation of Audit & Remediation

`kl-red-blue-audit` never edits production code. Instead, the handoff loop is:

1. Audit produces `.audit/HANDOFF_REMEDIATION.md` and `.audit/summary.json`.
2. **Main Coding Agent** (with full project/business context) handles each open item in one of two ways:
   - **FIX:** apply the minimal safe fix + add a permanent regression test inside the repo's normal test suite (never inside `.audit/`).
   - **WAIVE (`WAIVED_BY_DESIGN`):** if a finding is an intentional design decision (for example, a bootstrap admin email required for initial provisioning on a fresh VPS, or a documented SDK compatibility parameter), record it in `.audit/waivers.md` with exact scope, rationale, and revisit trigger.
3. Run `/kl-red-blue-audit re-audit` to verify fixes, re-attack the `git diff`, audit waivers via Cold Review, and issue the final verdict.

## 2. `.audit/waivers.md` Format

Keep human-readable explanations and one machine-parseable `<!-- AUDIT_WAIVERS_JSON ... -->` block so `scripts/audit_summary.py` tracks waivers accurately:

```markdown
# Accepted Design Decisions & Waivers

Document intentional `BY_DESIGN` exceptions here so subsequent Red Team rounds and Cold Review can distinguish deliberate trade-offs from unaddressed bugs.

> **Governance rule:** Waiving a `Critical` or `High` finding never hides it under a silent `PASS`. It remains surfaced under **Accepted Risks Requiring Owner Confirmation**, and Cold Review may challenge weak or over-broad rationales as `DISPUTED_WAIVER`.

<!-- AUDIT_WAIVERS_JSON
[
  {
    "finding_id": "RED-09",
    "severity": "Low",
    "status": "WAIVED_BY_DESIGN",
    "rationale": "Bootstrap admin email is strictly required for first-boot provisioning on an empty DB and only applies when 0 users exist.",
    "owner_confirmed": true,
    "revisit_trigger": "Before enabling multi-tenant public signups."
  }
]
-->
```

*(Keep an empty JSON array `[]` until the main coding agent or owner records real waivers.)*

## 3. Round N Red Diff Re-Auditor Prompt

```text
You are the ROUND <N> RED DIFF RE-AUDITOR.
Output language: <User's Language>.

RULES:
- STRICTLY READ-ONLY on project files. Write ONLY `<repo>/.audit/round-<NN>/red_findings.md`.
- Inspect `git diff <baseline>..HEAD`, `<repo>/.audit/waivers.md`, and `<repo>/.audit/round-01/blue_rebuttal.md`.
- Goal: Do NOT just repeat old findings. Try to BREAK the new fixes, hunt regressions/side effects, and check whether any `WAIVED_BY_DESIGN` item has a bypass outside its documented boundary.
- Verify prior PoC suites still block what they should.
- Number new findings `R<N>-01`.. with Severity, exact `file:line`, and exploit sketch.
```

Then run a Blue Verifier turn into `.audit/round-<NN>/blue_rebuttal.md` (with `AUDIT_FINDINGS_JSON`, also marking previously `CONFIRMED` findings that now pass their regression tests as `"verdict": "FIXED"`).

## 4. Cold Reviewer Prompt (Fresh Final Gate)

Launch a **brand-new isolated subagent** with zero conversation history:

```text
You are an INDEPENDENT COLD REVIEWER performing the final pre-release gate.
Output language: <User's Language> (keep verdicts/tags verbatim).

INPUTS (read ONLY these - no prior chat history or internal notes):
- Final `git diff <baseline>..HEAD`
- `SECURITY.md` / operator docs (if present)
- `<repo>/.audit/waivers.md`
- Exact verification test / CI / live-sandbox output logs

RULES:
- STRICTLY READ-ONLY on project files. Write ONLY `<repo>/.audit/cold_review.md`.
- Check for leftover Critical/High/Medium bugs, doc-vs-code drift (e.g., SECURITY.md promises something the code does not enforce), and weak or over-broad `WAIVED_BY_DESIGN` entries.
- **Anti-lazy-waiver authority:** If a waiver dismisses a real fixable vulnerability without compelling business/technical necessity or lacks a tight boundary, emit that finding ID in `AUDIT_FINDINGS_JSON` with `"verdict": "DISPUTED_WAIVER"`.
- Issue an explicit final line: `VERDICT: PASS`, `VERDICT: PASS_WITH_OWNER_CONFIRMATION`, or `VERDICT: HOLD_FOR_FIXES`.
- End with `<!-- AUDIT_FINDINGS_JSON ... -->` (use `"source": "cold-review"`, `"round": "cold-review"`).
```

## 5. Final Verdict Criteria (Computed by `audit_summary.py`)

- **`HOLD_FOR_FIXES`:** any open `CONFIRMED`, `PARTIAL`, `REAL_BUG`, or `DISPUTED_WAIVER` at severity `Critical`, `High`, or `Medium`.
- **`PASS_WITH_OWNER_CONFIRMATION`:** zero open `Critical`/`High`/`Medium` blockers, **but** at least one `Critical`/`High` `WAIVED_BY_DESIGN` exists (or any `owner_confirmed: false` waiver). Clearly present the **Accepted Risks Requiring Owner Confirmation** table before closing.
- **`PASS`:** zero open `Critical`/`High`/`Medium` blockers, zero `DISPUTED_WAIVER`s, and zero unconfirmed high-severity waivers. (Any remaining `Low`/`NEEDS_CONFIG_HARDENING` notes stay documented in the summary.)
