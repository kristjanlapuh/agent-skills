---
name: kl-live-web-research
description: >-
  Structured live web research with a persistent per-session local archive:
  query logs, deduplicated sources, clean Markdown snapshots of primary pages
  (raw/), an automatically maintained INDEX.md, and stdlib-only Python tools.
  Always responds, names sessions, and writes summaries in the user's language.
---

# Live Web Research (`kl-live-web-research`)

A self-contained skill that replaces ephemeral web AI chats with an organized local research workspace. Every research topic gets its own folder with verifiable primary-page snapshots (`raw/`), a chronological query log (`search-log.md`), deduplicated sources (`sources.json`), a preserved summary (`summary.md` -> `README.md`), and a single master index (`sessions/INDEX.md`).

All helper scripts live inside `scripts/` in this skill folder and rely only on the Python `3.10+` standard library (`trafilatura` is used automatically when installed). Set `RESEARCH_SESSIONS_DIR` to override the default `<cwd>/sessions` storage directory.

## Language Rule

**Always respond, name sessions, and write summaries and log notes in the user's language.** For example, when the user asks a question in English, reply in English; when asked in Spanish, German, Japanese, or any other language, write the answer, session title, findings, and summary in that language.

## Disclaimer (Use at Your Own Risk)

All research workflows, templates, and helper scripts in this skill are provided strictly for use at your own risk under the MIT license, without warranty of any kind. Always verify time-sensitive facts, pricing, legal terms, and technical specifications against primary sources before acting on them.

## Workflow (5 Steps)

1. **Resolve session identity:** when the `SessionStart` hook is enabled, it injects `conversationId` and a planned path without creating empty folders on disk. Otherwise, pick a stable `--conversation-id "<id>"`.
2. **Name the topic:** once the question is clear, set a concise title in the user's language and rename the folder slug:
   ```bash
   python "<skill-dir>/scripts/save_search.py" --conversation-id "<id>" --title "Concise topic title" --rename-slug
   ```
3. **Search live and capture primary sources:**
   - Run focused web searches (`search_web`) for comparisons, versions, specs, or current facts.
   - Fetch full public primary pages into `raw/` as clean Markdown:
     ```bash
     python "<skill-dir>/scripts/fetch_page.py" "https://example.com/article" --conversation-id "<id>"
     ```
   - Use a browser subagent for interactive or JavaScript-rendered pages.
   - **Access-control discipline:** never bypass paywalls, logins, `HTTP 401/403/429/451`, or CAPTCHA/anti-bot gates. If `fetch_page.py` returns `"blocked": true`, record the block honestly in the source note and use an accessible official alternative.
4. **Log incrementally after each step:**
   ```bash
   python "<skill-dir>/scripts/save_search.py" \
     --conversation-id "<id>" \
     --query "search query" \
     --tool search_web \
     --source "Source title|https://example.com/article|Brief note|raw/file.md" \
     --findings-file "<path-to-findings.md>"
   ```
   - For multi-line content, dollar signs (`$`), or backslashes (`\`), always use `--findings-file`, `--summary-file`, or `--stdin` JSON instead of inline quoted shell arguments.
5. **Synthesize and answer:**
   - Write the final summary to a UTF-8 file and save it with:
     ```bash
     python "<skill-dir>/scripts/save_search.py" --conversation-id "<id>" --summary-file "<path-to-summary.md>"
     ```
   - Reply in the user's language with the direct answer first, dated facts grounded in sources, and a clickable `file://` link to `<sessionDir>/README.md`.

## Index Maintenance

```bash
# Rebuild INDEX.md cleanly from session.json files on disk
python "<skill-dir>/scripts/rebuild_index.py"

# Also delete completely empty folders (0 queries, 0 sources, no raw/)
python "<skill-dir>/scripts/rebuild_index.py" --prune-empty
```

## Security & Quality Rules

- Never store passwords, API keys, tokens, or sensitive credentials inside research session folders.
- Always verify time-sensitive facts, prices, specifications, and documentation live, recording capture dates and `raw/` snapshots where available.
- Updating `--title` never overwrites an existing `summary.md`.
