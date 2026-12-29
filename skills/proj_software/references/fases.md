# Phases 1 to 5: agents and gates

> Moved from the `SKILL.md` of `proj_software`. Read it when entering each phase.
> Section numbers refer to `SKILL.md`.

## 2. The 5 Macro-phases

### Phase 1: Conception, System Design, Specification

**S0:** skip, or a short personal brainstorming.
**S1:** one-page PRD + 1-2 ADRs.
**S2+:** full.

**Agents** (escalated by level):
- `bigtech:product-manager`: vision, scope, roadmap, MVP
- `bigtech:ux-ui-designer`: journey and interface (if there is a UI)
- `bigtech:ux-writer`: microcopy and voice/tone (S2+)
- `bigtech:accessibility-specialist`: WCAG validation (S2+ client-facing)
- `bigtech:software-architect`: structure, stack, integration patterns
- `bigtech:security-engineer` (**Shift-Left**): threat model + cryptographic primitives + data classification

**Phase gates:**
- Problem validated (not invented)
- Pillars / outcome defined
- Non-functionals declared (latency, throughput, availability) **if there is a real SLO**
- One-way-door decisions recorded in ADR
- Threat model proportional to the stake

### Phase 2: Implementation

**Agents:**
- `bigtech:engineering-manager` (S3+): people management, mentoring and team growth
- `bigtech:engineering-coach` (S3+): IDP and deliberate practice of the engineer, without hierarchical authority; promotion and formal performance remain with `bigtech:engineering-manager`
- `bigtech:scrum-master` (S2+): agile facilitation
- `bigtech:tech-lead` (S3+): technical leadership per squad
- `bigtech:backend-engineer`: server-side
- `bigtech:frontend-engineer`: UI (desktop/web)
- `bigtech:mobile-engineer`: iOS/Android clients (if applicable)
- `bigtech:embedded-firmware-engineer`: firmware/IoT (if applicable)
- `bigtech:security-engineer` (**cross-cutting**): SAST/SCA in CI, critical code review in authentication/session/crypto

TDD guard: see "Phase 2" in `SKILL.md`.


**Gates:**
- Branch protection with the CI as the merge gate; review points out only what breaks the definition of done
- SAST/SCA clean
- Product-logic test passing in CI (TDD), per [`TESTES`](../../../docs/house/TESTES.md)

### Phase 3: Data, AI, MLOps

**S0/S1:** usually empty.
**S2+:** active if there is analytics/ML.

**Agents:**
- `bigtech:data-engineer`: pipelines, warehouse, lineage
- `bigtech:data-scientist`: models, stats, responsible AI
- `bigtech:ml-engineer`: MLOps in production
- `bigtech:applied-ai-engineer`: LLM/AI integration applied to the product
- `bigtech:security-engineer` (**cross-cutting**): PII governance in the pipeline, model supply chain, prompt injection if LLM

### Phase 4: Quality, Security, Compliance, Docs

**Agents:**
- `bigtech:qa-engineer`: testing of product logic (test floor)
- `bigtech:security-engineer` (**formal gatekeeper**): DAST + controlled pentest + report
- `bigtech:compliance-legal`: LGPD/GDPR/app store/OSS license (proportional)
- `bigtech:technical-writer`: API docs + how-to + reference

**Gates:**
- Branch CI green with the product-logic test
- Pentest report with zero critical/high
- Compliance: privacy policy published, OSS licenses clean
- Minimum docs: README + getting-started + reference

### Phase 5: Continuous Integration, Operation, Sustainment

**Agents:**
- `bigtech:devops-sre`: CI/CD, infra, SLO, incident response
- `bigtech:i18n-l10n-specialist`: locale/RTL/ICU/CLDR (if multi-locale)
- `bigtech:security-engineer` (**cross-cutting**): SecOps, WAF, IDS/IPS, secrets, IR playbook
- `bigtech:product-manager`: post-launch metrics, next cycle

**Gates:**
- CI/CD pipeline operating, from the CI template (on the project's CI provider)
- Observability (structured logs + metrics + traces)
- Backup + restore drill tested
- Runbook per critical alert
- Postmortem template ready
- Before go, run the checks in [`DEPLOY_CHECKLIST`](../../../docs/house/DEPLOY_CHECKLIST.md); the 7 phases apply to irreversible deploy: login, permission, token, secret, data deletion, schema and key rotation


## 3. Security shift-left (cross-cutting security-engineer)

`bigtech:security-engineer` operates in **all 5 phases**, not only in phase 4:

| Phase | Activity |
|---|---|
| 1. Conception | Threat modeling (STRIDE/PASTA) + choice of cryptographic primitives + data classification |
| 2. Implementation | SAST/SCA in CI blocking PRs; critical code review in auth/session/external IO |
| 3. Data/AI | PII governance, anonymization, model supply chain, prompt injection |
| 4. QA | DAST + fuzzing + controlled pentest + formal report |
| 5. Operation | WAF, IDS/IPS, secrets vault, IR playbook shared with `bigtech:devops-sre` |

**Calibrate per level:** S0 = not needed; S1 = OWASP Top 10 checklist; S2 = light threat model + SAST; S3+ = full DevSecOps.
