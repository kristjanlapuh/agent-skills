# Conflict Axes & Project Archetype Matrices

Load this file during **Phase 0 (Calibration)** only. Never paste these roles blindly - adapt every persona's name, specialty, incentives, and local legal/market grounding to the specific project under review.

## 1. The Structural Tension Rule

Every cluster consists of **exactly 3 personas** engineered to disagree on real trade-offs:

1. **Builder / Advocate** - Wants the project to ship cleanly and achieve its goal; optimizes for velocity, pragmatism, differentiation, and user value.
2. **Regulator / Purist / Methodologist** - Enforces law, standards, statistical rigor, long-term maintainability, ethics, or institutional credibility; refuses shortcuts.
3. **Hostile Adversary / Cynical Skeptic** - Actively tries to break, sue, reject, mock, churn from, or exploit the project from the outside (opposing counsel, tax/labor auditor, cynical buyer, investigative journalist, competitor, burned-out maintainer).

> A cluster where all three personas share the same worldview is defective and must be redesigned before Wave 1.

## 2. Jurisdiction & Live-Law Grounding Rule

LLMs strongly default to US law, US venture-capital norms, and generic "best practices" unless explicitly anchored. In Phase 0:

1. **Detect the real jurisdiction(s):** Where is the operator domiciled? Where are users/customers? Which supranational frameworks apply (e.g., EU GDPR/DSA/AI Act, UK GDPR, CCPA/CPRA, local civil/tax/labor/consumer codes)?
2. **Bind every legal, tax, labor, and regulatory persona** to those exact jurisdictions and official primary portals (e.g., `EUR-Lex`, `CURIA`, national statute databases, tax authority guidance, data protection authorities).
3. **Require live web verification** of statute numbers, thresholds, dates, fees, and registry rules in Round 1. If the jurisdiction cannot be determined from project inputs, ask the user at the Phase 0 checkpoint (or list `[UNVERIFIED]` in autonomous mode).
4. **Never fabricate certainty** about operator-specific status (signed contracts, tax registrations, active benefits, domain WHOIS, bank accounts, hidden DB rows). Always surface those as `[UNVERIFIED]`.

## 3. Depth Selection (`mini` vs. `full`)

- **`full` (default, 12 personas = 4 clusters × 3):** Use for launches, public commitments, ownership transitions, regulatory exposure, whitepapers, or irreversible architecture shifts.
- **`mini` (6 personas = 2 clusters × 3):** Pick the **2 highest-risk clusters** for the specific decision (usually the cluster with legal/financial blast radius + the cluster with product/architecture/reputation blast radius). Never drop the Hostile Adversary role.

## 4. Six Archetype Templates

### Archetype 1: SaaS / AI Product Launch

| Cluster | Builder / Advocate | Regulator / Purist | Hostile Adversary / Skeptic |
| :--- | :--- | :--- | :--- |
| **A - Market & Unit Economics** | `A1` GTM & pricing strategist | `A2` Financial analyst (LLM margins, churn, CAC/LTV, worst-case load) | `A3` Cynical paying buyer ("Why pay you instead of the base model or existing incumbent?") |
| **B - Product & Trust UX** | `B1` Product growth & onboarding lead | `B2` Accessibility, trust & retention designer | `B3` Time-poor frustrated end user who quits at the first friction point |
| **C - Law, Privacy & Enterprise Trust** | `C1` SaaS commercial counsel (ToS, DPA, SLA) | `C2` Jurisdiction-bound privacy/AI regulator (GDPR/AI Act/CCPA/sector rules) | `C3` Enterprise CISO / hostile competitor looking for procurement blockers or legal violations |
| **D - Engineering & Operations** | `D1` Solo/lean-team pragmatist | `D2` SRE & reliability architect (backups, DR, quotas, observability) | `D3` Vendor lock-in & outage skeptic (API deprecation, rate limits, billing shock) |

### Archetype 2: Open-Source Project Launch

| Cluster | Builder / Advocate | Regulator / Purist | Hostile Adversary / Skeptic |
| :--- | :--- | :--- | :--- |
| **A - Licensing & IP** | `A1` Open-source maintainer advocating adoption | `A2` OSS license & patent lawyer (MIT/Apache/GPL/AGPL, third-party deps, CLA) | `A3` Corporate legal reviewer checking whether a company can legally adopt or fork it |
| **B - Community & Sustainability** | `B1` Developer experience (DX) & docs lead | `B2` Veteran OSS maintainer guarding against burnout & scope creep | `B3` Impatient developer who abandons the repo after 2 minutes with the README |
| **C - Positioning & Competition** | `C1` Technical launch strategist (HN/Reddit/blog positioning) | `C2` Fair comparative evaluator ("Existing tool X already covers 80%; prove the delta") | `C3` Skeptical blogger/critic hunting hype, benchmarks flaws, or misleading claims |
| **D - Security & Maintenance** | `D1` Pragmatic integrator running it in production | `D2` Supply-chain & release-hygiene specialist (pinning, signing, `SECURITY.md`) | `D3` Breaking-change & upgrade pessimist auditing semver promises and EOL paths |

### Archetype 3: Business Model, Pricing, Partnership, or Ownership Transition

| Cluster | Builder / Advocate | Regulator / Purist | Hostile Adversary / Skeptic |
| :--- | :--- | :--- | :--- |
| **A - Law, Liability & IP** | `A1` Commercial/IT counsel protecting the operator | `A2` Data protection / sector regulator inspector | `A3` Opposing litigator trying to pierce liability shields, claim IP, or file injunctions |
| **B - Tax, Labor & Governance** | `B1` Governance / entity structuring advisor | `B2` Jurisdiction-bound tax & accounting advisor | `B3` Labor/benefits/anti-shadow-work auditor examining status conflicts and hidden compensation |
| **C - Reputation & Communications** | `C1` Crisis PR & anti-Streisand strategist | `C2` Brand & long-term positioning strategist | `C3` Skeptical investigative journalist applying archive/Wayback scrutiny |
| **D - Operations, Forensics & Continuity** | `D1` Transition & continuity planner (bus factor, exits) | `D2` Privacy-by-design & retention-minimizing architect | `D3` Digital forensics auditor hunting leftover accounts, metadata, archives, and dead links |

### Archetype 4: Media, Research, Whitepaper, or Public Initiative

| Cluster | Builder / Advocate | Regulator / Purist | Hostile Adversary / Skeptic |
| :--- | :--- | :--- | :--- |
| **A - Domain & Theory** | `A1` Empirical domain specialist | `A2` Critical theorist checking blind spots, bias, and framing | `A3` Ideological/realist critic attacking neutrality and institutional capture |
| **B - Practice, Audience & UX** | `B1` Field practitioner / working editor | `B2` Audience psychology & trust UX researcher | `B3` Academic sociologist diagnosing real-world incentives and gaming behavior |
| **C - Language, Data & Methods** | `C1` Computational/statistical evaluator (calibration, power, leakage) | `C2` Target-language / corpus / domain-data specialist (licensing, edge cases) | `C3` Low-cost production architect attacking cost, RAM, and latency assumptions |
| **D - Law & Regulation** | `D1` Copyright, TDM & database-rights specialist | `D2` Digital regulation counsel (privacy, platform law, AI labeling, media law) | `D3` Defamation / SLAPP opposing litigator targeting weakest published claims |

### Archetype 5: Hardware / IoT / Physical Product

| Cluster | Builder / Advocate | Regulator / Purist | Hostile Adversary / Skeptic |
| :--- | :--- | :--- | :--- |
| **A - Certification & Safety** | `A1` Compliance launch planner | `A2` CE/FCC/RoHS/RED/UL & product-liability regulator | `A3` Customs / market-surveillance inspector flagging missing marks or documentation |
| **B - Design & Manufacturing** | `B1` DFM / DVT engineer | `B2` Supply-chain & BOM realist (lead times, alternates, yield, RMAs) | `B3` Field repair technician auditing disassembly, spares, and failure modes |
| **C - User, Physical Safety & Security** | `C1` Industrial designer & ergonomics lead | `C2` Electrical/battery/RF safety & firmware-update engineer | `C3` Careless end user who skips the manual and abuses the device |
| **D - Economics & Warranty** | `D1` Go-to-market / crowdfunding strategist | `D2` Margin accountant (tooling, shipping, tariffs, returns, warranty reserve) | `D3` Cynical hardware reviewer comparing durability and price vs. off-the-shelf rivals |

### Archetype 6: Major Architecture Decision or System Migration

| Cluster | Builder / Advocate | Regulator / Purist | Hostile Adversary / Skeptic |
| :--- | :--- | :--- | :--- |
| **A - Architecture & Simplicity** | `A1` Clean-architecture specialist | `A2` "Boring technology" pragmatist | `A3` Future maintainer inheriting the codebase in 24 months with zero context |
| **B - Reliability, Security & Ops** | `B1` SRE / observability architect | `B2` Security & compliance boundary reviewer | `B3` FinOps / cost pessimist modeling peak load, egress, and surprise bills |
| **C - Migration & Data Integrity** | `C1` Zero-downtime migration strategist | `C2` DBA / data-integrity & backup verifier | `C3` Rollback pessimist assuming failure at 70% completion |
| **D - Product & Organization** | `D1` Delivery lead protecting roadmap velocity | `D2` Support & incident-response representative | `D3` Affected end user experiencing downtime or regressions |

## 5. Adapting Hybrid Projects

If a project spans two archetypes (for example, an AI SaaS selling to hospitals in Germany, or a civic portal undergoing an ownership transfer), mix clusters freely from different templates and replace generic labels with concrete local roles. Always keep **4 distinct clusters** (`full`) or **2 clusters** (`mini`), and name each member's specific tension target inside `manifest.json` (`stance` field).
