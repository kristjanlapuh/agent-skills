# kl-safe-disk-cleanup

A cross-platform, safety-first disk cleanup skill for any AI agent supporting the open [`SKILL.md`](https://agentskills.io/) format and Python `3.10+`.

Instead of blind one-click deletion, `kl-safe-disk-cleanup` runs a read-only audit first, separates local bytes from cloud placeholders (OneDrive, iCloud Drive, Dropbox), confirms your protected folders before touching anything, verifies exact `SHA256` duplicates while always keeping a canonical copy, quarantines files with a JSON rollback manifest, and offers resumable hash-verified offloading for large archives.

## Disclaimer - Use at Your Own Risk

Use this skill and its scripts strictly at your own risk, without warranty of any kind. Before moving, quarantining, offloading, modifying, or deleting any files or system settings, you are solely responsible for reviewing every command, inspecting dry-run output, and maintaining independent backups of irreplaceable data.

## Key Features

- **User's language automatically:** instructions and scripts are in English, while the agent asks confirmation questions and writes reports in whatever language you use.
- **Zero external dependencies:** Python `3.10+` standard library only, supporting Windows, macOS, and Linux.
- **Cloud placeholder protection:** detects OneDrive Files On-Demand / offline flags on Windows, `.icloud` stubs on macOS, and sparse evicted files on POSIX systems so they are never miscounted as local space or downloaded during hashing.
- **Dry-run by default:** `safe_clean.py` and `safe_offload.py` make zero filesystem changes until `--execute` is explicitly supplied.
- **Reversible quarantine and rollback:** moves cleaned items into a timestamped quarantine folder with `manifest.json`; one command (`--restore <manifest.json> --execute`) puts everything back where it came from.
- **Bit-exact duplicate detection:** three-stage filter (exact byte size -> partial hash -> full streaming `SHA256`) that protects your chosen roots and refuses to remove all copies of any file.
- **Verified archive offloading:** copies files you want to keep via `.part` files, independently verifies `SHA256` at the destination, skips already-verified files on re-runs, and only removes local copies when explicitly requested with `--delete-after-verify`.

## Safety Model (Risk Tiers)

| Tier | Examples | Default Handling |
|---|---|---|
| **Tier 1** | App/package caches, sync logs (excluding settings), temp files, crash dumps | Dry-run -> confirm -> quarantine or Trash |
| **Tier 2** | Old installers, incomplete downloads, rebuildable dev folders (`node_modules`, `.venv`, `target`) | Dry-run -> confirm -> quarantine or Trash |
| **Tier 3** | Bit-identical duplicate archives, videos, or downloads | `SHA256` verify -> keep canonical copy -> quarantine candidates |
| **Tier 4** | Hibernation file, Docker/WSL disks, Time Machine snapshots, system journals | Read-only hint + reviewable manual commands for user |
| **Tier 5** | Large personal archives to keep | Resumable `.part` copy + `SHA256` verification before optional removal |

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-safe-disk-cleanup
```

### One-Prompt Agent Install (Any `SKILL.md` Agent)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime) and paste:

```text
Install the kl-safe-disk-cleanup skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-safe-disk-cleanup):
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-safe-disk-cleanup/ (SKILL.md, README.md, and scripts/) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using). Remove the temporary folder afterward.
3. Run a read-only check: `python "<SKILLS_DIR>/kl-safe-disk-cleanup/scripts/disk_audit.py" --help` to confirm everything loads cleanly.
4. Confirm the installed path and show me how to start my first read-only disk audit.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-safe-disk-cleanup/` into your agent's skills directory (`<SKILLS_DIR>/kl-safe-disk-cleanup/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).
3. Ask your agent to run a read-only disk audit on your home directory before deciding on any cleanup phase.

## Directory Layout

```text
skills/kl-safe-disk-cleanup/
├── SKILL.md
├── README.md
└── scripts/
    ├── cleanup_lib.py
    ├── disk_audit.py
    ├── find_duplicates.py
    ├── safe_clean.py
    └── safe_offload.py
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
