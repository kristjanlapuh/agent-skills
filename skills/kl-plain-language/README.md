# kl-plain-language

An opt-in skill for any AI agent supporting the open [`SKILL.md`](https://agentskills.io/) format that applies the **ISO 24495-1:2023** plain-language standard on demand.

Instead of bloating your global rules with 200 lines of "be concise, do not fluff" instructions (or ruining creative and long-form writing), invoke `/kl-plain-language` only when you want crisp, structured, action-first answers.

## Disclaimer - Use at Your Own Risk

Use this skill strictly at your own risk, without warranty of any kind. Always verify critical legal, medical, financial, or production-technical instructions independently before relying on them.

## Key Features

- **Zero dependencies:** pure `SKILL.md`, no scripts, no API keys, no external tools.
- **Manual opt-in only:** stays out of the way for articles, essays, storytelling, or detailed legal analysis until you explicitly call it.
- **Two clear scopes:** apply it to a **single reply** (default) or for the **entire session** until turned off.
- **ISO 24495-1:2023 principles:** every response aims to be **relevant**, **findable**, **understandable**, and **usable**.
- **Full technical accuracy preserved:** trims filler, not safety warnings, edge cases, exact paths, or command flags.
- **Works in any language:** instructions are in English; output matches whatever language you write in.

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-plain-language
```

### One-Prompt Agent Install (Any `SKILL.md` Agent)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime) and paste:

```text
Install the kl-plain-language skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-plain-language):
1. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-plain-language/ (SKILL.md and README.md) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using).
2. Remove the temporary folder afterward.
3. Confirm the installed path and show me how to call /kl-plain-language for one reply or a whole session.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-plain-language/` into your agent's skills directory (`<SKILLS_DIR>/kl-plain-language/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).

## Usage Examples

- **Single reply:**
  > `/kl-plain-language` Explain why my Docker container exits with code 137.
- **Whole session:**
  > Run this entire session using `/kl-plain-language`.
- **Rewrite existing text or AI output:**
  > Rewrite this email using `/kl-plain-language` without losing any deadline or pricing detail.

### Before / After

- **Before (typical AI reply):**
  > Great question! That's a really common situation many developers run into when working with Docker. Essentially, what's happening here is that exit code 137 typically indicates that your container was stopped by the operating system using a `SIGKILL` signal, which very frequently happens when the container hits its memory limit and triggers the Out-Of-Memory killer...
- **After (`/kl-plain-language`):**
  > **Cause:** Exit code `137` means `SIGKILL` (`128 + 9`), usually triggered when the container exceeds its memory limit (OOM killer).
  >
  > **Check:** `docker inspect <container> --format='{{.State.OOMKilled}}'`
  >
  > **Fix:** Increase `--memory` (or `deploy.resources.limits.memory` in Compose) or investigate the process memory spike before restarting.

## Directory Layout

```text
skills/kl-plain-language/
├── SKILL.md
└── README.md
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
