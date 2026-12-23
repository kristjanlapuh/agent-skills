---
name: kl-safe-disk-cleanup
description: >-
  Cross-platform, safety-first disk cleanup workflow with read-only auditing,
  cloud placeholder protection (OneDrive/iCloud/Dropbox), interactive risk
  boundaries, SHA256 duplicate detection, reversible quarantine/rollback
  manifests, and verified archive offloading. Always responds and writes
  reports in the user's language.
---

# Safe Disk Cleanup (`kl-safe-disk-cleanup`)

A self-contained, cross-platform workflow for freeing disk space safely, piece by piece, on Windows, macOS, and Linux. Every script relies only on the Python `3.10+` standard library and lives inside `scripts/` in this skill folder.

## Language Rule

**Always respond, ask confirmation questions, and write summaries and reports in the user's language.** For example, when the user writes in English, respond in English; when asked in Spanish, German, Japanese, or any other language, ask confirmation questions and write summaries and reports in that language.

## Disclaimer (Use at Your Own Risk)

All disk auditing, cleaning, quarantine, deletion, offloading, and system-level hints in this skill are provided strictly for use at the user's own risk, without warranty of any kind. The author accepts no liability for data loss, file corruption, downtime, or unintended system changes. Always keep independent backups of irreplaceable files before modifying or removing anything.

## Non-Negotiable Safety Invariants

1. **Read-only audit before any action:** never delete, move, or uninstall anything during initial analysis.
2. **Never hydrate or miscount cloud placeholders:** files evicted to cloud storage (OneDrive Files On-Demand, iCloud Drive `.icloud` stubs, sparse evicted files) are skipped from local totals and duplicate hashing so they are never downloaded or falsely counted.
3. **Explicit Protected List:** before the first move or deletion, ask the user which folders, projects, models, and applications must stay untouched, and pass them via `--protect`.
4. **Dry-run preview by default:** run `safe_clean.py` and `safe_offload.py` without `--execute` first and show the user exactly what will be affected.
5. **Reversible quarantine before permanent deletion:** default to `--mode quarantine` (which writes a JSON `manifest.json` supporting `--restore`) or `--mode trash`. Only use `--mode permanent --execute --confirm-permanent` when the user explicitly requests permanent deletion of already-reviewed items.
6. **Mandatory confirmation between phases:** stop and ask for explicit approval before executing each risk tier.
7. **Post-cleanup verification:** run `safe_clean.py --verify-protected` after cleanup phases and report before/after free space plus rollback instructions.
8. **Explicit risk reminder:** before running the first `--execute` operation in a session, explicitly remind the user (in the user's language) that all disk modifications run strictly at their own risk and that maintaining independent backups of irreplaceable data remains their responsibility.

## Workflow (6 Phases)

### Phase 1 - Read-Only Disk Audit

Run `disk_audit.py` on the target root (default: user home directory):

```bash
python "<skill-dir>/scripts/disk_audit.py" --path "<target-dir>" --json-out "<temp-report.json>"
```

Present a concise breakdown:
- Current volume total, used, free, and percentage.
- Cloud placeholders safely skipped (count and logical size).
- **Tier 1:** known safe caches, logs, and temp folders (noting that app settings such as OneDrive `settings/` and `ListSync/` are excluded).
- **Tier 2:** rebuildable dev folders (`node_modules`, `.venv`, `venv`, `target`, `.next`, `__pycache__`), old installers, and incomplete downloads.
- **Tier 4 hints:** OS-level space consumers (hibernation, Docker/WSL disks, Time Machine local snapshots, systemd journal, package caches) for manual review.

### Phase 2 - Risk-Boundary Interview

Before touching any file, ask the user short, concrete questions to establish four lists:
1. **Protected List** (personal archives, active projects, `.env`/credentials, local AI models, games, app settings).
2. **Safe-to-Clean List** (which Tier 1 caches/logs and Tier 2 rebuildable folders or stale installers may be cleaned).
3. **Duplicate Scan Roots** (which folders to scan for exact `SHA256` duplicates and which keep strategy to use: `oldest`, `newest`, or `shortest-path`).
4. **Archive/Offload Candidates** (large files the user wants to keep on an external SSD, NAS, or backup mount).

### Phase 3 - Tier 1 Cleanup (Caches, Logs, Temp)

1. Preview with dry-run (no `--execute`):
   ```bash
   python "<skill-dir>/scripts/safe_clean.py" --targets "<path1>" "<path2>" --protect "<protected1>" --label tier1-caches
   ```
2. Show the user the exact list and total size, and wait for confirmation.
3. Execute with `--mode quarantine` (or `--mode trash` if requested):
   ```bash
   python "<skill-dir>/scripts/safe_clean.py" --targets "<path1>" "<path2>" --protect "<protected1>" --label tier1-caches --mode quarantine --execute
   ```
4. Report before/after free space and the rollback `manifest.json` path.

### Phase 4 - Tier 2 Cleanup (Stale Installers, Rebuildable Dev Folders, Old App Versions)

- Handle rebuildable folders (`node_modules`, `.venv`, `target`, etc.) and old downloads via `safe_clean.py` (dry-run -> confirm -> execute with `--label tier2-dev` or `--label tier2-downloads`). Remind the user that code, `.git`, and `.env` remain untouched and dependencies can be restored with their package manager.
- For duplicate or unused side-by-side app versions (e.g., an older app left behind after an upgrade), list the exact versions and uninstall commands for user confirmation rather than deleting program folders blindly.

### Phase 5 - Tier 3 Exact Duplicate Detection (`SHA256`)

1. Run read-only scan:
   ```bash
   python "<skill-dir>/scripts/find_duplicates.py" --roots "<dir1>" "<dir2>" --min-size-mb 10 --keep-strategy oldest --protect "<protected1>" --plan-out "<dups_plan.json>"
   ```
2. Show every duplicate group with `KEEP` vs `CANDIDATE` paths and total recoverable bytes.
3. Preview with `safe_clean.py --plan "<dups_plan.json>" --protect "<protected1>"`.
4. After explicit user approval, execute in quarantine mode:
   ```bash
   python "<skill-dir>/scripts/safe_clean.py" --plan "<dups_plan.json>" --protect "<protected1>" --label duplicates --mode quarantine --execute
   ```
   `safe_clean.py` re-verifies that each group's canonical `KEEP` copy still exists before moving any candidate.

### Phase 6 - Tier 4 System Toggles, Tier 5 Verified Offload, and Final Verification

- **Tier 4 (OS-level toggles):** never run elevated/admin system modifications silently. Provide clear, reviewable commands or a short script for the user to run explicitly (e.g. `powercfg /h off` on Windows, `tmutil` inspection on macOS, `journalctl` / `apt clean` on Linux, Docker image pruning).
- **Tier 5 (large archives to keep):** use `safe_offload.py` (dry-run first, then `--execute`). Measure transfer speed early; only add `--delete-after-verify` if the user explicitly wants local copies removed after independent `SHA256` verification succeeds:
  ```bash
  python "<skill-dir>/scripts/safe_offload.py" --sources "<archive-dir>" --dest "<external-drive-or-nas>" --protect "<protected1>"
  ```
- **Final check:**
  ```bash
  python "<skill-dir>/scripts/safe_clean.py" --verify-protected "<protected1>" "<protected2>"
  ```
- Provide a final summary table (before/after free space per phase), list all rollback manifests with exact `--restore "<manifest.json>" --execute` commands, and note how to empty the quarantine folder later once the user confirms everything runs smoothly.

## Safety Rules

- Never store credentials, tokens, or sensitive content in cleanup logs or plans.
- Never bypass OS permissions or run administrative commands silently.
- Never delete files matching forbidden system paths, `.ssh`, `.gnupg`, `.aws`, `.git`, `.env`, or the user's home directory root.
- Always treat `dry-run` as mandatory before every `--execute`.
