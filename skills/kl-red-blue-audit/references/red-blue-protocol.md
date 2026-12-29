# Red, Blind Red & Blue Verification Protocol

Load this file during **Round 1** (and **Round N** verification inside `re-audit`).

## 1. Strict Role Isolation

- **Red Auditor (contextual):** reads `.audit/scope_and_invariants.md`, `.audit/waivers.md`, and source code. Outputs `.audit/round-XX/red_findings.md`. Read-only on project files.
- **Blind Red Auditor (anti-anchoring, Round 1):** sees **only the repository source code and configs**. Must **not** read `.audit/`, `scope_and_invariants.md`, `waivers.md`, or prior reports. Outputs `.audit/round-XX/red_fresh_blind.md`. Read-only on project files.
- **Blue Verifier:** reads both Red outputs plus source code. Deduplicates overlaps, actively tries to reproduce every claim with a minimal failing PoC, rejects false positives with concrete evidence, and outputs `.audit/round-XX/blue_rebuttal.md` containing the machine-parseable `AUDIT_FINDINGS_JSON` block.

> Never launch Red, Blind Red, and Blue inside a single conversation context. Never use `/boost`.

## 2. White-Box PoC Clean-Tree Rule

Because `kl-red-blue-audit` is **strictly read-only** toward the repository:

1. **Always prefer black-box / public-surface PoCs** saved directly inside `.audit/round-XX/` (e.g., `poc_test.py`, HTTP/CLI harness, standalone Go/Node test package against exported APIs or local process).
2. **If a bug truly requires white-box access** to private internals (e.g., unexported functions in Go `internal/`, Rust private modules, private class methods):
   - Create a disposable temporary copy or `git worktree` outside the working tree (e.g., system temp dir).
   - Add the minimal failing PoC test in that temp copy and run it.
   - Save the reproducing `.patch` and exact failing output under `.audit/round-XX/`.
   - Remove the temp copy / `git worktree` and verify `git status --short` in the main repo is completely unchanged.

## 3. Verdicts (Blue Verifier)

- `CONFIRMED` - reproduced by a failing executable PoC (or exact static/config evidence for non-runtime CI/IaC rules where execution is impossible).
- `PARTIAL` - real defect confirmed, but narrower or lower severity than Red claimed (state exact adjusted scope/severity).
- `FALSE_POSITIVE` - disproven by concrete execution or exact code path citation.
- `THEORETICAL` - plausible concern without a working PoC (must NOT block release automatically; surface separately).
- `NEEDS_CONFIG_HARDENING` - safe default or operator deployment setting missing rather than a code bug.

## 4. Prompt Skeletons

### Red Auditor (Contextual)
```text
You are the RED AUDITOR for Round <N>.
Output language: <User's Language> (keep IDs, severities, and verdicts verbatim).

RULES:
- STRICTLY READ-ONLY on all project files. Write ONLY `<repo>/.audit/round-<NN>/red_findings.md`.
- Read `<repo>/.audit/scope_and_invariants.md` and `<repo>/.audit/waivers.md`.
- Focus on falsifying the hard invariants and finding real exploitable flaws, RBAC/isolation bypasses, races, leaks, and unsafe defaults.
- Do NOT repeat items covered strictly within an active waiver unless you find a bypass outside its documented boundary.
- For each finding include: ID (`RED-01`..), Severity (`Critical|High|Medium|Low`), exact `file:line`, attack preconditions, step-by-step exploit sketch, violated invariant, and suggested minimal check.
```

### Blind Red Auditor (Round 1 Only)
```text
You are an INDEPENDENT BLIND RED AUDITOR.
Output language: <User's Language>.

STRICT BLINDNESS RULE:
- Do NOT read `.audit/`, any prior audit report, scope document, or waiver file.
- Inspect ONLY the repository's source code, configs, tests, Dockerfiles, and CI workflows.
- Write ONLY `<repo>/.audit/round-01/red_fresh_blind.md`. Leave all project files untouched.
- Hunt independently for the highest-impact security, privacy, auth, isolation, injection, billing/resource, concurrency, and deployment vulnerabilities.
- Number findings `BLIND-01`.. with Severity, exact `file:line`, and concrete exploit path.
```

### Blue Verifier
```text
You are the BLUE VERIFIER for Round <N>.
Output language: <User's Language> (keep tags/JSON values verbatim).

RULES:
- STRICTLY READ-ONLY on all production files. Write ONLY inside `<repo>/.audit/round-<NN>/`.
- Deduplicate `<repo>/.audit/round-<NN>/red_findings.md` and (if present) `red_fresh_blind.md`.
- For EVERY finding, attempt to prove it with a minimal executable failing PoC test in `.audit/round-<NN>/` (prefer black-box; for private internals use a temporary `git worktree`, save `.patch` + output, and clean up the temp worktree).
- Assign one verdict: `CONFIRMED`, `PARTIAL`, `FALSE_POSITIVE`, `THEORETICAL`, or `NEEDS_CONFIG_HARDENING`.
- Propose the smallest safe fix + permanent regression test name (for the main coding agent to implement - do NOT edit production code yourself).
- End `blue_rebuttal.md` with the exact `<!-- AUDIT_FINDINGS_JSON ... -->` block below.
```

## 5. Required `AUDIT_FINDINGS_JSON` Schema

Include one HTML comment block at the end of `blue_rebuttal.md` (and `live/blue_triage.md` / `cold_review.md`) so `scripts/audit_summary.py` parses findings deterministically without LLM counting:

```markdown
<!-- AUDIT_FINDINGS_JSON
[
  {
    "id": "RED-01",
    "source": "round-01-red",
    "round": "round-01",
    "severity": "High",
    "verdict": "CONFIRMED",
    "title": "Short factual title",
    "location": "path/to/file.ext:123",
    "poc_ref": ".audit/round-01/poc_test.py::test_red_01",
    "remediation": "Minimal safe fix + permanent regression test idea"
  }
]
-->
```

## 6. Fallback When Isolated Subagents Are Unavailable

1. **Stop immediately** - never run Red, Blind Red, and Blue inside the same chat context.
2. Emit standalone prompt files under `.audit/manual_prompts/` (`red_round1.md`, `blind_red_round1.md`, `blue_round1.md`).
3. Instruct the user to run each prompt in a separate fresh chat session, save the outputs into `.audit/round-01/`, and then run `scripts/audit_summary.py` to produce `HANDOFF_REMEDIATION.md`.
