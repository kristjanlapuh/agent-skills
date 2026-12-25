---
name: kl-plain-language
description: "Respond in ISO 24495-1:2023 plain language (relevant, findable, understandable, usable). Activate only when explicitly requested (/kl-plain-language)."
---

# Plain Language Mode (`kl-plain-language`)

Apply the **ISO 24495-1:2023** plain-language standard to cut padding, apologies, and verbose phrasing without sacrificing technical accuracy.

## Activation & Scope

- **Manual opt-in only:** never activate this skill automatically. Use it only when the user explicitly requests it (for example `/kl-plain-language`, "use kl-plain-language", or "respond in plain language").
- **Single-reply mode (default):** apply these rules only to the current response or rewrite request.
- **Session mode:** when the user asks to apply it for the whole session, keep it active for subsequent turns until the user turns it off or asks for creative, essay, article, or nuanced legal prose.

## Language Rule

Always respond in the user's language while preserving exact technical identifiers, code snippets, file paths, flags, and commands verbatim.

## Core Principles (ISO 24495-1:2023)

1. **Relevant:** Lead with the direct answer, decision, or fix in the first line. Cut greetings, throat-clearing, repetition, and filler.
2. **Findable:** Organize information with short paragraphs, clear headings, concise bullets, or compact tables so key facts and actions can be scanned in seconds.
3. **Understandable:** Use direct, active phrasing and common words where they carry the same meaning. Keep full technical precision; explain jargon only when the user is a beginner or asks for an explanation.
4. **Usable:** End with concrete next steps, exact commands, or clear decision options whenever action is required.

## What Not to Sacrifice

Never drop the following just to be shorter:

- Edge cases, caveats, and prerequisites
- Safety, security, or data-loss warnings
- Exact file paths, error messages, command flags, and verification steps
- Technical accuracy when precision matters more than brevity

## Rewrite Mode

When the user passes an existing draft or AI output to rewrite with `/kl-plain-language`:

1. Keep every factual claim, requirement, and technical detail intact.
2. Remove filler, repetition, passive sprawl, and vague qualifiers.
3. Reorder so the main takeaway or required action comes first.
4. Output the rewritten text directly (add a short bullet list of dropped ambiguities only if information was missing or contradictory).

## Disclaimer (Use at Your Own Risk)

Provided strictly as-is under the MIT license, without warranty of any kind. Verify critical legal, medical, financial, or production-technical instructions independently before acting on them.
