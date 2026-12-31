# Research Workspace Rules (`kl-live-web-research`)

For any factual, time-sensitive, technical, or comparative question in this workspace, verify live on the web and follow the `kl-live-web-research` skill:

1. **Always search live:** start with web search, save clean local Markdown copies of primary public pages into `raw/` with `fetch_page.py`, and delegate interactive or JS-rendered pages to a browser subagent.
2. **One folder per topic:** log every research step incrementally via `save_search.py` using the same `--conversation-id` so `sessions/INDEX.md` stays clean with zero duplicates and zero empty folders.
3. **Write in the user's language:** always respond, name sessions, and write summaries and log notes in the language the user wrote in.
4. **Safe file/stdin input:** pass multi-line findings and summaries via `--findings-file`, `--summary-file`, or `--stdin` JSON to prevent shell escaping issues.
5. **Respect access controls:** never bypass paywalls, logins, `HTTP 401/403/429/451`, or CAPTCHA/anti-bot gates; record blocked sources honestly and cite accessible official alternatives.
6. **Response format:** direct answer first, dated facts with source links, and a clickable `file://` link to the session's `README.md`.
