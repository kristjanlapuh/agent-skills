# Standalone Offline HTML Documentation Blueprint

Load this file when generating `08_<project>_docs.html` in **Mode 2 (`pass2`)** or **Mode 3 (`html-only`)**.

## 1. Hard Architectural Constraints

1. **Single self-contained file:** Inline all CSS (`<style>`) and vanilla JS (`<script>`) inside one UTF-8 (no BOM), LF (`\n`) HTML file.
2. **Strict offline / CSP compatibility:** Zero external CDNs, zero external web fonts, zero remote `<script>`, `<link rel="stylesheet">`, `<img>`, `<source>`, or CSS `url(...)`/`@import` references. Must render identically when opened via `file://` with no internet and when served under `Content-Security-Policy: default-src 'self'`.
   - Regular outbound `<a href="https://...">` documentation hyperlinks are allowed and should use `target="_blank" rel="noopener noreferrer"` where appropriate.
3. **Single-source version stamping:** Read the canonical version string from `audit_baseline.json` (or the repository's version source of truth) and stamp it consistently in the header, metadata block, and footer. Never invent a version number.
4. **Zero secrets or internal noise:** Never include real API keys, tokens, private URLs/credentials, internal task tags, marketing superlatives, emojis, curly quotes, or em/en-dashes.

## 2. Visual System (Brand-Adapted or Neutral Default)

- **If the repository defines a visual identity** (for example `docs/BRAND.md`, design tokens in CSS, or a compact SVG brand mark): reuse its exact color variables, typography stack, corner-radius cap, and inline vector mark.
- **Otherwise use this neutral monochrome technical default:**
  - Dark theme (`[data-theme="dark"]` / `:root`): canvas `#0a0a0c`, surface `#111114`, elevated `#18181c`, border `#27272f`, text `#f1f1f4`, muted `#9e9ea9`, accent `#e4e4e7`, primary button `#ededf0` with `#0a0a0c` text, semantic green `#22c55e`, amber `#f59e0b`, red `#ef4444`, cyan `#06b6d4`.
  - Light theme (`[data-theme="light"]`): canvas `#f5f5f6`, surface `#ffffff`, elevated `#fafafa`, border `#dedee3`, text `#111114`, muted `#52525b`, accent `#18181b`, primary button `#18181b` with `#ffffff` text, semantic green `#15803d`, amber `#b45309`, red `#dc2626`, cyan `#0e7490`.
  - System font stacks only (`system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` and `ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace`).
  - `font-variant-numeric: tabular-nums;` on counts, tables, version numbers, and metrics.
  - Strict 3-tier corner radius scale capped at `7px` (`7px` panels/cards, `5px` buttons/inputs/code blocks, `3px` badges/inline code). Avoid `999px` capsule pills (`border-radius: 50%` only on tiny `6px` status dots if used).

## 3. Required Interactive Features (Vanilla JS Only)

1. **Theme Switcher (`System` / `Dark` / `Light`):** Persisted in `localStorage` inside a `try/catch` block (works safely under restricted `file://` origins) and falling back to `prefers-color-scheme`.
2. **Client-Side Live Search / Filter:** Instant case-insensitive filtering over navigation links, sections, configuration tables, headers, and error lookup rows, showing a clean empty-state message when zero items match.
3. **Sticky Sidebar TOC + Mobile Drawer:** Highlight the active section while scrolling, keep anchor scrolling smooth and offset cleanly below any sticky topbar, and collapse gracefully into a toggleable drawer on narrow viewports (`<= 960px`).
4. **Copy-to-Clipboard on Code Blocks:** Lightweight inline copy button on `<pre>` blocks with graceful status text (`Copied` / `Select to copy` fallback if `navigator.clipboard` is unavailable under `file://`).
5. **Print Stylesheet (`@media print`):** Hide sidebar/search/copy buttons, force crisp light background and readable dark text, and prevent awkward page breaks inside code blocks or table rows (`break-inside: avoid`).

## 4. Accessibility & Semantic HTML Requirements

- Proper landmarks: `<a class="skip-link" href="#main-content">Skip to content</a>`, `<header>`, `<nav aria-label="Documentation">`, `<main id="main-content">`, and exactly **one** `<h1>` in the document.
- Required `<head>` meta tags: `<meta charset="utf-8">`, `<meta name="viewport" content="width=device-width, initial-scale=1">`, and descriptive `<title>`.
- Keyboard focus visibility: `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`.
- Responsive tables wrapped in scrollable containers (`overflow-x: auto`) so mobile viewports (`390px`) do not overflow horizontally.
- Touch targets of at least `44px` height for primary mobile nav/control buttons.
- Every internal `<a href="#id">` must resolve to an existing element `id` on the page.
- WCAG AA contrast for body text, muted metadata, badges, and buttons in both Dark and Light themes.

## 5. Recommended Information Architecture

Adapt sections to the project while keeping navigation scannable (6-10 top-level groups):
1. Overview & Architecture Summary (what it is, core invariants, version badge, source links)
2. Quickstarts (local runtime, Docker/container Compose, first verification)
3. Configuration & Environment Precedence Matrix
4. API / CLI / Header / Schema Reference
5. Use-Case Playbooks (6-8 collapsible or anchored recipes)
6. Security, Privacy & Operational Boundaries (including intentional `CLOSED_BY_DESIGN` notes)
7. Troubleshooting & Error Lookup Table
8. Document Metadata / Changelog Sync Note

## 6. Deterministic Validation Gate

After generating `08_<project>_docs.html`, always run:

```bash
python "<skill-dir>/scripts/verify_doc_artifacts.py" \
  --paths ".audit/doc-dx/08_<project>_docs.html" \
  --expected-version "<version>" \
  --no-capsule-radius \
  --ascii-only \
  --fail-on-error
```

Note: omit `--ascii-only` only when the user explicitly requests non-ASCII documentation prose (for example accented characters in another language).
