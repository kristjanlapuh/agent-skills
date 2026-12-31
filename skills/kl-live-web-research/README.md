# kl-live-web-research

Replace ephemeral AI web chats with a persistent, verifiable local research workspace for any AI agent supporting the open [`SKILL.md`](https://agentskills.io/) format and Python 3.10+.

Every research question gets its own local folder with dated query logs, deduplicated sources, clean Markdown snapshots of primary pages (`raw/`), a preserved summary (`summary.md` -> `README.md`), and a single master `sessions/INDEX.md`.

## Disclaimer - Use at Your Own Risk

Use this skill, its templates, and its scripts strictly at your own risk, without warranty of any kind. Always verify time-sensitive facts, pricing, legal terms, and technical specifications against primary sources before relying on them.

## Key Features

- **User's language automatically:** skill files and scripts are in English, while the agent responds, names sessions, and writes summaries and log notes in your language.
- **Zero mandatory dependencies:** Python 3.10+ standard library only (optionally uses `trafilatura` when installed, with clean stdlib fallback).
- **Clean archive with no empty clutter:** lazy `SessionStart` hook skips subagents and creates folders only on the first actual write (`fetch_page.py` or `save_search.py`).
- **Noise-free Markdown snapshots:** strips `<nav>`, `<header>`, `<footer>`, `<aside>`, `<form>`, and `<noscript>`, and records `<link rel="canonical">`.
- **Honest anti-bot detection:** detects HTTP `401/403/429/451` and common anti-bot markers cleanly (`"blocked": true`) without attempting bypasses.
- **Reliable summaries and index:** file-locked writes keyed by `conversationId`, separate `summary.md` preserved on renames, safe UTF-8 and file/stdin inputs, plus `rebuild_index.py --prune-empty`.

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-live-web-research
```

### One-Prompt Agent Install (Any `SKILL.md` Agent)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime) and paste:

```text
Install the kl-live-web-research skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-live-web-research) and set up my local research workspace:
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-live-web-research/ (SKILL.md, README.md, scripts/, and templates/) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using). Remove the temporary folder afterward.
3. Ask me where to create my research workspace (or use ./general-search if a folder is already open), create sessions/ inside it, copy templates/AGENTS.md to <workspace>/AGENTS.md (or CLAUDE.md / GEMINI.md if your runtime expects that filename), and optionally copy templates/hooks.json to <workspace>/.agents/hooks.json if your runtime supports SessionStart command hooks (with <SKILLS_DIR> replaced by the real path to my skills directory).
4. Add a .gitignore (sessions/, __pycache__/, *.pyc, .sessions_index.lock) and run `python "<SKILLS_DIR>/kl-live-web-research/scripts/rebuild_index.py" --sessions-dir "<workspace>/sessions"` to verify the setup.
5. Confirm all created paths and show me how to start my first research session.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-live-web-research/` into your agent's skills directory (`<SKILLS_DIR>/kl-live-web-research/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).
3. Copy `templates/AGENTS.md` into your research workspace root (for example `general-search/AGENTS.md`, or rename it to `CLAUDE.md` / `GEMINI.md` if your runtime expects that filename).
4. Optional (for runtimes supporting `SessionStart` command hooks, such as Claude Code or Google Antigravity): copy `templates/hooks.json` into `<workspace>/.agents/hooks.json` and replace `<SKILLS_DIR>` with the real path to your skills directory.
5. Optional: set `RESEARCH_SESSIONS_DIR` to store sessions outside `<workspace>/sessions`.

## Directory Layout

```text
skills/kl-live-web-research/
├── SKILL.md
├── README.md
├── scripts/
│   ├── session_lib.py
│   ├── session_start.py
│   ├── fetch_page.py
│   ├── save_search.py
│   └── rebuild_index.py
└── templates/
    ├── AGENTS.md
    └── hooks.json
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
