# kl-live-web-research

Replace ephemeral AI web chats with a persistent, verifiable local research workspace for **Google Antigravity** and compatible agents supporting `SKILL.md` and Python 3.10+.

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

### One-Prompt Agent Install (Recommended)

Open a new chat in Google Antigravity and paste the prompt below. Your agent will fetch the repository, install `kl-live-web-research`, set up a local research workspace, wire the `SessionStart` hook, and verify Python 3.10+.

```text
Install the kl-live-web-research skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-live-web-research) and set up my local research workspace:
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-live-web-research/ (SKILL.md, README.md, scripts/, and templates/) into my global skills directory (~/.gemini/config/skills/kl-live-web-research/ on macOS/Linux, or %USERPROFILE%\.gemini\config\skills\kl-live-web-research\ on Windows). Remove the temporary folder afterward.
3. Ask me where to create my research workspace (or use ./general-search if a folder is already open), create sessions/ inside it, copy templates/GEMINI.md to <workspace>/GEMINI.md, and copy templates/hooks.json to <workspace>/.agents/hooks.json with <SKILLS_DIR> replaced by the real path to my global skills directory.
4. Add a .gitignore (sessions/, __pycache__/, *.pyc, .sessions_index.lock) and run `python "<SKILLS_DIR>/kl-live-web-research/scripts/rebuild_index.py" --sessions-dir "<workspace>/sessions"` to verify the setup.
5. Confirm all created paths and show me how to start my first research session.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-live-web-research/` into your global skills directory:
   - **Windows:** `%USERPROFILE%\.gemini\config\skills\kl-live-web-research\`
   - **macOS / Linux:** `~/.gemini/config/skills/kl-live-web-research/`
3. Copy `templates/GEMINI.md` into your research workspace root (e.g. `general-search/GEMINI.md`).
4. Optional: copy `templates/hooks.json` into `<workspace>/.agents/hooks.json` and replace `<SKILLS_DIR>` with the real path to your skills directory.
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
    ├── GEMINI.md
    └── hooks.json
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
