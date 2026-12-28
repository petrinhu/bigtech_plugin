<!--
  docs/house sync
  origem: vault claudebrain / pipeline_release_1.0.md
  sync_date: 2026-12-28
  hmac_vault_sha256: dfdf346ca6de0665e42add5273edda2d58787486cbcf607dd8582199c4614e8c
  transformacoes: T1=0 T2=0 T3a=0 T3=0 T4=0 T5=0 T6=3 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# Pipeline Completo: From the Idea to Release 1.0 of an Application

> Professional reference for the complete digital product development cycle: phases, sub-phases, parallel paths, deliverables, human roles and the **responsible agent** at each stage. Integrated with the C-level constellation in [[ORG]] and with the leadership theory in [[lideranca_pipeline_release]].

Applicable canonical manuals: [[CONTRACT]] (code), [[TESTES]] (quality), [[AGILE]] (cadence), [[DEPLOY_CHECKLIST]] (deploy), [[AUDITORIAS]] (checklists). Hub: [[Standards]].

---

## Pipeline overview

```mermaid
flowchart TD
    F0["0. Ideation"] --> F1["1. Discovery"] --> F2["2. Definition"] --> F3["3. Design"] --> F4["4. Architecture"] --> F5["5. Eng Setup"]
    F5 --> F6a["6a. Frontend"]
    F5 --> F6b["6b. Backend"]
    F5 --> F6c["6c. Mobile"]
    F6a --> F7["7. QA"]
    F6b --> F7
    F6c --> F7
    F6a --> F8["8. SecOps"]
    F6b --> F8
    F6c --> F8
    F7 --> F9["9. Beta"]
    F8 --> F9
    F9 --> F10["10. GTM"] --> F11["11. Release 1.0"] --> F12["12. Post"]
    F12 -. learning .-> F1
```

**Text alternative for the flow** (equivalent to the diagram above, for screen readers): the pipeline advances in sequence through phases 0. Ideation, 1. Discovery, 2. Definition, 3. Design, 4. Architecture and 5. Eng Setup. From Setup onward, development branches into three parallel tracks (6a. Frontend, 6b. Backend and 6c. Mobile), which converge into two simultaneous phases: 7. QA and 8. SecOps. Both feed 9. Beta, followed by 10. GTM, 11. Release 1.0 and 12. Post. The learning from phase 12 feeds back into 1. Discovery, closing the cycle.

Each phase has internal loops (a discovery loops back to Discovery, a bug loops back to Dev). The pipeline is **iterative within each phase, sequential between macro-phases**.

### Phase, C-level and agent map

Who leads each phase (details and full RACI in [[ORG]] section 4):

| Phase | C-level (agent) | Operational agents |
|---|---|---|
| 0. Ideation | Celso (CEO) | product-manager |
| 1. Discovery | Capitolino (CPO) | product-manager, ux-ui-designer |
| 2. Definition | Capitolino (CPO) | product-manager |
| 3. Design | Capitolino (CPO) | ux-ui-designer, visual-design-director, ux-writer, accessibility-specialist |
| 4. Architecture | Caetano (CTO) | software-architect, security-engineer |
| 5. Eng Setup | Caetano (CTO) | devops-sre, tech-lead |
| 6. Development | Caetano (CTO) + Cosmo (COO) | frontend/backend/mobile-engineer, devops-sre |
| 7. QA | Caetano (CTO) | qa-engineer, accessibility-specialist |
| 8. Security/Compliance | Narciso (CISO) + Cláudio (CLO) | security-engineer, compliance-legal |
| 9. Beta | Capitolino + Caetano | qa-engineer, technical-writer, customer-success, support-engineer |
| 10. GTM | Camilo (CMO) | product-marketing-manager, growth-engineer, content-seo, pr-comms, community-manager |
| 11. Release 1.0 | Celso (CEO) coordinates | release-manager, devops-sre, tech-lead, qa-engineer |
| 12. Post | Capitolino (CPO) | data-scientist, product-manager, customer-success, support-engineer |

Before starting, **Cósimo (Chief of Staff)** classifies the size and recommends the pipeline variant (see "Pipeline variants by size (anti over-engineering)" below); the user confirms. In a small project, phases collapse and most agents stay dormant.

When AI is a product capability, **Caio (CAIO)** joins (Phases 2, 4, 6-8, 12) and delegates `applied-ai-engineer` (LLM feature: prompt, agent, RAG app, eval app, guardrail) and `ml-engineer` (infra/MLOps), in parallel with Cândido (CDO) on the data side. Boundary: CDO governs the data, CAIO governs the model and the use of AI. A one-off Claude integration does NOT wake CAIO (it uses only the `claude-api` skill + `applied-ai-engineer`).

---

## Phase 0: Ideation and Conception

### 0.1. Problem identification
Origin of the idea: own pain, market observation, poorly solved job to be done, technological opportunity (new API, new AI model, new regulation). Initial formulation in one sentence: "For [user], who [context/problem], our product is [category] that [key differentiator]."

### 0.2. Value and growth hypothesis
- **Value**: users will want and use it.
- **Growth**: there is an economically viable acquisition channel.

### 0.3. Ultra-fast validation (short cycle)
Exploratory interviews (5 to 10 people from the target audience), analysis of existing solutions (search, app stores, Reddit, niche forums), smoke test (landing page with an interest form + low paid traffic). Decision: **go / no-go / pivot**.

### 0.4. Deliverables
One-pager for the idea, list of hypotheses, interview summary (3 to 5 insights).

### 0.5. Leadership
Celso (CEO) prepares the go/no-go recommendation; the decision belongs to the user. Support: Capitolino (CPO) via `product-manager`. Human roles: Founder, PM, UX Researcher, Domain Expert.

---

## Phase 1: Discovery and Strategy

### 1.1. User research
- **Qualitative**: 8 to 15 in-depth interviews, contextual whenever possible.
- **Quantitative**: surveys (Typeform, Google Forms), public data.
- **Ethnographic**: observation in the real environment (clinic, office, home).

### 1.2. Competitive analysis
Competitor matrix (features, price, UX, positioning), own SWOT, feature gap analysis.

### 1.3. Strategic frameworks
Personas (3 to 5 archetypes), Jobs to Be Done, Value Proposition Canvas (Osterwalder), Business Model Canvas, Lean Canvas (lean alternative).

### 1.4. Market and segmentation
TAM / SAM / SOM. Beachhead market (narrow initial market).

### 1.5. Deliverables
Discovery report, documented personas, validated BMC + Lean Canvas, prioritized list of problems.

### 1.6. Leadership
Capitolino (CPO) leads, via `product-manager` and `ux-ui-designer`. Support: Celso (CEO), Camilo (CMO). Human roles: PM, UX Researcher, Business Analyst, Data Analyst.

---

## Phase 2: Product Definition

### 2.1. PRD (Product Requirements Document)
1. Context and problem. 2. Objectives (business + user). 3. Personas and scenarios. 4. MVP scope (in/out). 5. Functional requirements. 6. Non-functional (performance, security, accessibility, LGPD). 7. Success criteria and metrics. 8. Risks and dependencies.

### 2.2. MVP definition
MoSCoW (Must/Should/Could/Won't), RICE (Reach x Impact x Confidence / Effort), Kano model (delight vs basic).

### 2.3. Metrics (instrumentation from day 1)
North Star Metric, HEART (Happiness, Engagement, Adoption, Retention, Task success), AARRR (Acquisition, Activation, Retention, Referral, Revenue). Cândido (CDO) joins here when data is a central asset.

### 2.4. Roadmap
Now / Next / Later (instead of a rigid schedule). Milestones: Alpha, Closed Beta, Open Beta, GA (1.0).

### 2.5. Deliverables
Approved PRD, roadmap, initial backlog (GitHub Projects).

### 2.6. Leadership
Capitolino (CPO) is the author, via `product-manager`. Support: Caetano (CTO) for technical feasibility. Human roles: PM, Tech Lead, UX Lead, stakeholders.

---

## Phase 3: Design (UX + UI)

### 3.1. Information architecture
Card sorting, tree testing, sitemap, navigation flow.

### 3.2. User flows and journeys
Flow diagrams (Whimsical, Miro, FigJam), journey map with pain points and opportunities.

### 3.3. Wireframes (low-fidelity)
Quick sketches, focus on structure. Validated in unmoderated tests (Maze, UserTesting).

### 3.4. Mockups (high-fidelity)
Finished screens in Figma, componentized from the start.

### 3.5. Design system
Tokens (colors, typography, spacing, shadows, radii), base components, documentation (Storybook when there is code), built-in accessibility.

### 3.6. Interactive prototyping
Clickable prototype in Figma, moderated tests with 5 to 8 users per iteration (Nielsen's rule).

### 3.7. Accessibility (WCAG 2.2 AA minimum)
Contrast, keyboard navigation, screen readers (NVDA, VoiceOver), alt text, semantic labels.

### 3.8. Microcopy and UX writing
Tone and voice of the brand, useful error messages, onboarding copy.

### 3.9. Deliverables
Documented design system, screens for all MVP flows, navigable prototype, handoff (Figma Dev Mode, Zeplin).

### 3.10. Leadership
Capitolino (CPO), via `ux-ui-designer`, `ux-writer`, `accessibility-specialist`. Human roles: UX Designer, UI Designer, UX Writer, Design System Engineer, Accessibility Specialist.

---

## Phase 4: Technical Architecture

### 4.1. Stack decisions
Criteria: maturity, community, hiring, fit with the team, performance, operating cost. Areas: web frontend, mobile (native vs cross-platform), backend, database (relational/NoSQL/search), cache, queues, storage.

### 4.2. Architectural pattern
Modular monolith (recommended for 1.0 in most cases), microservices (only if justified by scale or organization), serverless/edge, event-driven (heavy asynchronous flows).

### 4.3. Data modeling
ERD, normalization vs deliberate denormalization, migrations (Flyway, Liquibase, native), soft delete and auditing.

### 4.4. API design
REST with OpenAPI 3.x or GraphQL, versioning, standardized errors (RFC 7807), pagination/filtering/sorting, rate limiting.

### 4.5. Security by design
OAuth 2.1/OIDC or server-side session, RBAC/ABAC, TLS 1.3 and AES-256-GCM, Argon2id for passwords, secrets management (Vault, Secrets Manager, .env never in the repo), threat modeling with STRIDE. Narciso (CISO) joins already at this stage.

### 4.6. Infrastructure
Cloud (AWS/GCP/Azure) or VPS (Hetzner, Hostinger) or shared hosting. IaC (Terraform, OpenTofu, Pulumi), containers and orchestration only when needed, CDN.

### 4.7. ADRs (Architecture Decision Records)
Short document per decision: context, decision, consequences, alternatives. Versioned. Skill `create-adr`.

### 4.8. Deliverables
C4 diagram, initial ADRs, OpenAPI/GraphQL spec, ERD, threat model.

### 4.9. Leadership
Caetano (CTO), via `software-architect` (collaborative mode: options before writing the canonical version) and `security-engineer`. Support: Narciso (CISO). Human roles: Tech Lead, Solution Architect, Security Engineer, DBA, SRE.

---

## Phase 5: Engineering Setup (DevEx Foundation)

### 5.1. Repository and workflow
Monorepo (Turborepo, Nx) or polyrepo, branching (trunk-based, GitHub Flow, GitFlow), Conventional Commits + automated changelog.

### 5.2. CI/CD
Selective CI ([[TESTES]] T15): lint, type-check, tests, build, SAST, license analysis; the full platform matrix runs at closing, not on every push. CD: automatic deploy to staging on merge, promotion to production. Package (AppImage, Flatpak, installer) only on the tag. Tools: GitHub Actions.

### 5.3. Environments
local, dev, staging, production. Parity through environment variables (12-factor). Staging with synthetic or anonymized data.

### 5.4. Observability
Structured JSON logs (Loki, ELK), metrics (Prometheus + Grafana), tracing (OpenTelemetry), errors (Sentry), uptime (UptimeRobot, Better Stack).

### 5.5. Feature flags
LaunchDarkly, Unleash, ConfigCat or in-house. Enables dark launch, gradual rollout, kill switch.

### 5.6. Engineering documentation
Operational README, ONBOARDING.md, RUNBOOK.md, ARCHITECTURE.md.

### 5.7. Leadership
Caetano (CTO), via `devops-sre` and `tech-lead`. Human roles: DevOps/SRE, Platform Engineer, Tech Lead.

---

## Phase 6: Development (Parallel Paths)

Multiple tracks in parallel, synchronized by Cosmo (COO) through daily standups, sprint planning (Scrum) or light cadences (Shape Up, Kanban). See [[AGILE]]. Each part is done in its own worktree, and the `main` branch receives the part only at the moment it is published; the merge is done by the main thread, between one publication and the next.

### 6a. Frontend Web
Setup: bundler (Vite, esbuild), linter/formatter (ESLint/Biome/Prettier), TypeScript strict. Implementation: design system components, state (local -> context -> store), routing, lazy loading, i18n. Performance: Core Web Vitals (LCP, INP, CLS), Lighthouse CI, bundle analysis. Agent: `frontend-engineer`.

### 6b. Backend / API
Setup: domain structure (light DDD) or layers, middleware (logging, auth, rate limit, CORS, validation). Implementation: endpoints conforming to OpenAPI, service layer separated from transport, repositories, versioned migrations, background jobs. Performance: profiling, N+1, indexes, cache (Redis), connection pooling. Agent: `backend-engineer`.

### 6c. Mobile (if applicable)
iOS (Swift + SwiftUI/UIKit, Xcode Cloud/Fastlane), Android (Kotlin + Compose, Gradle/Fastlane), cross-platform (React Native + Expo, Flutter). App Store Connect and Play Console early (approval takes time), TestFlight and Internal Testing. Agent: `mobile-engineer`.

### 6d. DevOps (continuous)
Production provisioning, tested backups (restore drills), DR plan (RTO and RPO). Agent: `devops-sre`.

### 6e. Leadership
Caetano (CTO) technically, Cosmo (COO) in cross-functional execution. Human roles: Frontend, Backend, Mobile, Full-stack, SRE, Tech Lead.

---

## Phase 7: QA and Testing

Pyramid or trophy (Kent C. Dodds). Details in [[TESTES]].

### 7.1. Unit
Isolated functions and classes (Jest, Vitest, PyTest, JUnit, Catch2). Coverage is a useful metric, not a target: focus on critical paths.

### 7.2. Integration
Multiple modules, real database or test container, API contracts (Pact, Schemathesis).

### 7.3. End-to-end
Playwright, Cypress, Selenium. Minimal smoke suite on every deploy. Critical scenarios (login, main flow, checkout).

### 7.4. Non-functional
Performance/load (k6, JMeter, Locust), accessibility (axe-core, Pa11y, Lighthouse), compatibility (BrowserStack), visual regression (Chromatic, Percy).

### 7.5. UAT
Stakeholders and real users validate before release. Criteria in Given/When/Then.

### 7.6. Bug triage
Severity (S0 to S4) x priority (P0 to P3), SLAs per level, bug bash before milestones.

### 7.7. Leadership
Caetano (CTO), via `qa-engineer` and `accessibility-specialist`. Human roles: QA Engineer, SDET, Performance Engineer, Accessibility Specialist.

---

## Phase 8: Security and Compliance

### 8.1. Application Security
SAST (Semgrep, SonarQube, CodeQL), DAST (OWASP ZAP, Burp), SCA (Dependabot, Snyk, Renovate), secrets scanning (Gitleaks, TruffleHog), container scanning (Trivy, Grype). Enable Dependabot for security updates: CI tests each update, and the user approves.

### 8.2. Pentest
External or internal team. Minimum coverage: OWASP Web + API Top 10. Report with severity, PoC, remediation.

### 8.3. Regulatory compliance (Brazil + global)
LGPD (legal basis, purpose, minimization, ROPA, DPIA), GDPR (EU users), HIPAA (US health). Medical apps in Brazil: CFM Resolution 1.821/2007, 2.314/2022 (telemedicine), 20-year retention of medical records, ANVISA RDC 657/2022 for SaMD.

### 8.4. Legal documents
Terms of Use, Privacy Policy, cookie notice, DPA with subprocessors.

### 8.5. Incident response
Incident runbook, communication plan (internal, users, ANPD within 3 business days for a security incident that may cause relevant risk or damage to data subjects (Resolução CD/ANPD nº 15/2024, arts. 4º a 6º); data subjects within the same 3 business days (art. 9º)), tabletop exercises.

### 8.6. Leadership
Narciso (CISO) on the technical side via `security-engineer`; Cláudio (CLO) on the legal side via `compliance-legal`. Human roles: Security Engineer, Pentester, DPO, Legal Counsel, Compliance Officer. Skill `security-threat-model`.

---

## Phase 9: Pre-Launch (Alpha to Beta)

### 9.1. Internal alpha (dogfooding)
The whole team uses the product, weekly bug bash, active telemetry.

### 9.2. Closed beta
50 to 500 invited users, optional NDA, direct feedback channel (Discord, Slack, form), fast iteration.

### 9.3. Open beta / Early Access
Waitlist in waves, focus on stability (not new features), objective graduation criteria (bug rate, D7/D30 retention, NPS).

### 9.4. User documentation
Help center (Intercom Articles, HelpScout, public Notion), onboarding videos, FAQ, public changelog.

### 9.5. Support and CS training
Service playbook, macros, tools (Zendesk, Intercom, Crisp), SLA. Agents: `customer-success` (onboarding, retention) and `support-engineer` (technical support, triage).

### 9.6. Leadership
Capitolino (CPO) + Caetano (CTO), with Cosmo (COO) on operations, via `qa-engineer`, `technical-writer`, `customer-success`, `support-engineer`, `community-manager`. Human roles: CSM, Support Engineer, Technical Writer, Community Manager.

---

## Phase 10: Go-To-Market (GTM)

In parallel with Phase 9. Led by Camilo (CMO).

### 10.1. Positioning
Clear positioning statement. April Dunford: competitive context, unique attributes, value, who cares.

### 10.2. Pricing and packaging
Freemium, free trial, subscription, pay-per-use, perpetual license. Clear pricing page, A/B tests. Financial lens of Confúcio (CFO).

### 10.3. Marketing site / landing
Clear hero, social proof, demo/video/GIF, obvious CTA, technical SEO (sitemap, schema.org, Core Web Vitals).

### 10.4. Content
Technical or domain blog, launch in communities (Reddit, HackerNews, Product Hunt, IndieHackers), pre-launch newsletter.

### 10.5. PR and partnerships
Press kit, pitch to the press, influencers and thought leaders in the vertical.

### 10.6. ASO (if app)
Title and subtitle, screenshots and video, description with keywords, localization, review strategy.

### 10.7. Marketing analytics
GA4 or Plausible/Fathom, consistent UTMs, multi-touch attribution.

### 10.8. Leadership
Camilo (CMO), via `product-marketing-manager`, `growth-engineer`, `content-seo`, `pr-comms`, `community-manager`. B2B revenue with Cícero (CRO), pricing with Confúcio (CFO). Human roles: CMO, PMM, Content Marketer, Growth Engineer, PR Specialist, Marketing Designer, Community Manager.

---

## Phase 11: Release 1.0 (GA, General Availability)

### 11.1. Release readiness checklist
- [ ] S0/S1 bugs resolved.
- [ ] Crash rate below 0.5% of sessions.
- [ ] Critical paths covered by tests written before the code (the coverage number is a consequence, not a target).
- [ ] Pentest passed, P0/P1 closed.
- [ ] Legal documents published and reviewed by a lawyer.
- [ ] User documentation complete.
- [ ] Support team trained.
- [ ] Monitoring and alerts configured.
- [ ] Incident runbooks ready.
- [ ] Rollback plan tested.
- [ ] Backups verified.
- [ ] Capacity for expected peak x 3.
- [ ] DR drill in the last 90 days.
- [ ] LGPD ROPA updated.

The 7-phase rite of [[DEPLOY_CHECKLIST]] applies only to the changes it lists.

### 11.2. Deploy strategy
Blue-green (two environments, instant switch), canary (1% -> 5% -> 25% -> 100% with metric observation), feature flags (technical release decoupled from product release).

Publication in parts: one part at a time in a queue, so an error costs only that part. Before publishing, the history and the changelog are recorded, with the size limit checked, and orphan processes are stopped by pid. After the deploy, run a short smoke test; if it fails twice, roll back automatically. If the check in production fails, re-check with the stored package instead of republishing.

### 11.3. War room (launch day)
Celso (CEO) coordinates. Present: PM, Tech Lead, on-call SRE, engineers from critical areas, senior support, communications/PR, leadership on standby.

### 11.4. Coordinated communication
Press release at time T, email to the waitlist, blog post, social media, Product Hunt (Tuesdays perform better), Show HN, relevant Reddit threads.

### 11.5. Active monitoring
Dashboard with error rate, p50/p95/p99 latency, throughput, conversion, sign-ups per minute, real-time infra cost. Alerts in a dedicated channel. Notify the user of every production error.

### 11.6. Technical postmortem (D+1 to D+7)
What went well, what failed, surprises, action items. Blameless.

### 11.7. Leadership
Celso (CEO) coordinates the war room and takes the go/no-go recommendation to the user, who decides; Caetano (CTO) and Camilo (CMO) execute; Cosmo (COO) keeps the pace. Operational coordination via `release-manager`, with `devops-sre`, `tech-lead`, `qa-engineer`, `support-engineer`, `pr-comms`. Human roles: Release Manager, on-call SRE, Tech Lead, PM, Support, PR.

---

## Phase 12: Post-Launch

### 12.1. Stabilization (hypercare)
Focus on reported bugs, performance, support. Hypercare: team on alert, small and frequent releases.

### 12.2. Metrics analysis
North Star (evolution), activation funnel (where it stalls), retention cohorts (D1, D7, D30), NPS/CSAT. Cândido (CDO) via `data-scientist`.

### 12.3. Customer feedback loop
Interviews with active and churned users, ticket analysis (common categories), feature requests triaged.

### 12.4. Planning for 1.1
Roadmap review with real data, backlog re-prioritization, decision on the findings of continuous research.

### 12.5. Continuous optimization
Incremental A/B testing, revisited performance budgets, onboarding refinement driven by the funnel.

### 12.6. Mature operations
Regular cadence (weekly, biweekly), tech debt sprints, periodic security audit (quarterly, see [[AUDITORIAS]]).

### 12.7. Leadership
Capitolino (CPO) on the roadmap, via `product-manager`, `data-scientist`, `customer-success` (retention) and `support-engineer` (ongoing support). Support: Caetano (CTO) for stability, Camilo (CMO) for growth. Human roles: PM, Data Analyst/Scientist, Customer Success, Support, Engineers, SRE.

---

## Pipeline variants by size (anti over-engineering)

Who classifies, re-evaluates and recommends: **Cósimo (Chief of Staff)** (agent `cosimo-chief-of-staff`); the user decides. Criteria in [[lideranca_pipeline_release]] section 5. Details in [[ORG]] section 5.

| Variant | Size | How the pipeline changes |
|---|---|---|
| **Pipeline-Early** | early (minimalist or small project) | Phases 0-2 become a one-pager; 3 becomes a wireframe; 4 becomes 3 ADRs; 6-8 continuous; 9-12 lean. Only Celso and Caetano active. No ceremony. |
| **Pipeline-Lean** | early (early-stage, 2-20 people) | Phases 0-3 light but explicit (PMF matters). Capitolino, Camilo (light) and Narciso (if sensitive data) join. Kanban/Shape Up. |
| **Pipeline-Padrão** | scale (50-500 people) | 12 complete phases. Core constellation + Cosmo. Formal agile cadence. RACI active. |
| **Pipeline-Completo** | bigtech (500+ people) | Full constellation (+ Cândido, Caio if AI is a capability, Confúcio, Cícero, Cláudio). Multi-product, each with its own sub-pipeline. |

Criticality outweighs headcount: a small project that touches medical records, money or PII keeps Narciso (CISO) and Cláudio (CLO) active even in Pipeline-Early.

---

## Annex A: Map of professionals and agents

| Area | Human roles | Agents |
|---|---|---|
| Leadership/Product | CEO, CTO, CPO, PM, PMM, Product Owner, Business Analyst | celso-ceo, caetano-cto, capitolino-cpo, product-manager, business-analyst |
| Design | UX Researcher, UX/UI Designer, UX Writer, Design System Eng, Accessibility, Motion | ux-researcher, ux-ui-designer, visual-design-director, ux-writer, accessibility-specialist |
| Engineering | Tech Lead, Frontend, Backend, Mobile, Full-stack, Data Eng, ML Eng, AI Eng (LLM app), DBA, Solution Architect | software-architect, tech-lead, frontend/backend/mobile-engineer, data-engineer, ml-engineer, applied-ai-engineer |
| Platform/Ops | DevOps, SRE, Platform Eng, Network Eng, Security Eng, Pentester | devops-sre, network-engineer, security-engineer, network-security-engineer |
| Quality | QA, SDET, Performance Eng | qa-engineer, performance-engineer |
| Business/Support | CSM, Support Eng, Community Manager, Technical Writer | customer-success, support-engineer, community-manager, technical-writer |
| Marketing/Growth | CMO, Growth Eng/PM, Content/SEO, PR, Community | camilo-cmo, product-marketing-manager, growth-engineer, content-seo, pr-comms, community-manager |
| Revenue/Sales | CRO, RevOps, Sales | cicero-cro, revenue-ops |
| Legal/Compliance/Audit | Legal Counsel, DPO, Compliance Officer, Internal Auditor | claudio-clo, compliance-legal, internal-auditor |
| Management | Engineering Manager, Scrum Master, Producer, Release Manager | engineering-manager, scrum-master, game-producer, engineering-coach, release-manager |

---

## Annex B: Tool stack

| Category | Options |
|---|---|
| Product management | GitHub Projects |
| Documentation | Notion, Confluence, Obsidian, BookStack |
| Design | Figma, Penpot, Sketch |
| Whiteboarding | Miro, FigJam, Excalidraw, tldraw |
| Repository | GitHub |
| CI/CD | GitHub Actions |
| Observability | Grafana Stack, Sentry, Datadog, UptimeRobot |
| Communication | Slack, Discord, Mattermost, Zulip |
| Support | Intercom, HelpScout, Crisp, Plain |
| Analytics | GA4, Plausible, PostHog, Amplitude |
| A/B testing | GrowthBook, PostHog, LaunchDarkly |
| Pentest | Burp Suite, OWASP ZAP, Nuclei, Caido |

---

## Annex C: Common anti-patterns

1. Building before interviewing users.
2. MVP scope becoming a full product (the V is viable, not complete).
3. Postponing security and LGPD (rework and fines).
4. Postponing observability (debugging production without structured logs is blind).
5. Not automating deploy from the start (compound friction).
6. Skipping accessibility (re-architecting a11y later costs more).
7. Launching without a rollback plan.
8. Marketing on a fragile product (burns reputation).
9. Solid product without marketing (it does not sell itself).
10. No clear ownership of incidents.
11. **Over-engineering**: applying the bigtech pipeline to a small/early project (countered by Cósimo).

---

## Annex D: Size per phase (small product, 1 to 5 people)

What each phase produces is in the phase section (0 to 12). Use the size, that is, the number of deliverables and decisions of each phase, to calibrate the process. This annex does not estimate time: do not use duration to plan or to communicate to the user.

---

## Links

- [[ORG]] (constellation, RACI, pending items) · [[lideranca_pipeline_release]] (C-level theory)
- [[Standards]] · [[CONTRACT]] · [[TESTES]] · [[AGILE]] · [[DEPLOY_CHECKLIST]] · [[AUDITORIAS]]
- CLAUDE · TODO · Projects
