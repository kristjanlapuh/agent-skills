# agent-skills

A curated monorepo of reusable, local-first AI agent skills built for **Google Antigravity** and compatible tools that support `SKILL.md`.

Every skill lives under `skills/kl-<name>/` and follows two rules:

- **100% English under the hood, user's language on output:** instructions, templates, and scripts are written in English, while agents are instructed to respond, name sessions, and write summaries in whatever language you use.
- **Minimal dependencies and local control:** standard library tools wherever possible, no vendor lock-in, and no hidden cloud backends.

## Skills

| Skill | What it does | Requirements | Guide |
|---|---|---|---|
| `kl-live-web-research` | Persistent, verifiable local web research workspace per session: query logs, deduplicated sources, clean `raw/` Markdown snapshots, preserved summaries, and a single master `INDEX.md` | `Python 3.10+` | [README](./skills/kl-live-web-research/README.md) · [Walkthrough](https://lapuh.fyi/en/guides/local-research-workspace) |
| `kl-safe-disk-cleanup` | Cross-platform, safety-first disk cleanup workflow: read-only audit, cloud placeholder protection, `SHA256` duplicate scanner, reversible quarantine with rollback manifests, and verified archive offloading | `Python 3.10+` | [README](./skills/kl-safe-disk-cleanup/README.md) |
| `kl-seo-geo` | Local-first, zero-dependency SEO, GEO, and Agentic UX audit playbook: Python URL inspector (sitemap sampling, baseline diff, optional PageSpeed v5 & slow link check), stateless cold GEO citation tester (`geo_cold_test.py`), AI crawler rules, Schema.org JSON-LD, IndexNow CI/CD, and Google Search Console REST + optional MCP (`GENERATIVE_AI`) workflows | `Python 3.10+` | [README](./skills/kl-seo-geo/README.md) · [Walkthrough](https://lapuh.fyi/en/guides/google-search-console-mcp-and-kl-seo-geo) |
| `kl-plain-language` | Manual opt-in ISO 24495-1:2023 plain-language mode (`/kl-plain-language`): crisp, scannable, action-first replies or full sessions without losing technical accuracy | `SKILL.md only` | [README](./skills/kl-plain-language/README.md) |
| `kl-dissent-council` | Two-round blind adversarial specialist council (`6` or `12` isolated subagents + mandatory cross-examination) for pre-code strategy, legal, pricing, product, whitepaper, hardware, and architecture reviews with stdlib Python scripts | `Isolated subagents + Python 3.10+` | [README](./skills/kl-dissent-council/README.md) |
| `kl-red-blue-audit` | Tech-agnostic, strictly read-only Red vs. Blue code security audit (Scope Architect, Red + Blind Red, Blue PoCs, optional loopback Live Sandbox with canary leak scanning, Re-Audit/Waivers, and Cold Review) with stdlib Python scripts | `Isolated subagents + Python 3.10+` | [README](./skills/kl-red-blue-audit/README.md) |
| `kl-doc-dx-audit` | Read-only, code-first documentation drift audit, DX friction review, and offline HTML/manual writer (Pass 1 audit -> Pass 2 verify & publish) with stdlib Python scripts | `Python 3.10+` | [README](./skills/kl-doc-dx-audit/README.md) |

## Installing a Skill

1. **Recommended (one-prompt install):** open a skill's `README.md` from the table above and paste its install prompt into your agent.
2. **Manual install:** clone this repository and copy the desired `skills/kl-<name>/` folder into your global skills directory:
   - **Windows:** `%USERPROFILE%\.gemini\config\skills\kl-<name>\`
   - **macOS / Linux:** `~/.gemini/config/skills/kl-<name>/`

```bash
git clone https://github.com/kristjanlapuh/agent-skills.git
```

## Contributing & Conventions

- Skill folder: `skills/kl-<name>/`
- Frontmatter: `name: kl-<name>` in `SKILL.md`
- Self-contained: keep all helper scripts inside the skill folder with no hardcoded user paths
- License: MIT

## Disclaimer - Use at Your Own Risk

Every skill, instruction file, template, and script in this repository is provided strictly for use at your own risk, without warranty of any kind. You are solely responsible for reviewing every proposed action, inspecting dry-run output, and maintaining independent backups before modifying, moving, offloading, or deleting files or system settings. Simulated specialist reviews (such as `kl-dissent-council`) are not licensed legal, tax, medical, or financial advice, and security audits (`kl-red-blue-audit`) must never be run against live production systems or third-party targets without explicit authorization.

## License

MIT License - Copyright (c) 2026 [Kristjan Lapuh](https://lapuh.fyi/) (see [LICENSE](./LICENSE)).
