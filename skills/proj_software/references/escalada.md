# Escalation track (small → large) and levels S3 and S4

> Moved from the `SKILL.md` of `proj_software`. Read it when the project shows signs of changing level, or when it is already S3 or S4.
> Section numbers refer to `SKILL.md`.

## 5. Escalation track (small → large)

Projects grow. Recognize the **signals** and migrate **incrementally**, not big-bang.

### Signals that indicate a level migration

**S0 → S1:**
- It will be used in production / other people will use it
- It needs regular updates / deploys
- The cost of a bug has become non-trivial

**Actions:** copy the CI template (section 8); introduce tests for the critical parts, a proper README, minimal monitoring.

**S1 → S2:**
- 3+ people coding
- Multiple components (front + back)
- Compliance comes in (basic LGPD)
- SLA with a client

**Actions:** introduce short PRD, ADRs, light threat model, SAST/SCA in CI, basic observability (logs + healthcheck).

**S2 → S3:**
- 8+ devs in squads
- Coordinated releases across teams
- Multiple regions / multi-locale
- Analytics / ML in production

**Actions:** introduce tech leads, `bigtech:engineering-manager` per area (management and mentoring), scrum master, data engineering, formal design system, runbooks, formal SLO, capacity planning.

**S3 → S4:**
- 30+ devs
- Regulated compliance (PCI, HIPAA, SOX)
- Critical (financial, health, life)
- Large multi-tenant

**Actions:** introduce dedicated compliance, mature DevSecOps security, a formal mentoring/coaching track under the `bigtech:engineering-manager`, change management process, capacity engineering, multi-region DR tested.

### Refactor to support growth (not rewrite)

- **A well-factored modular monolith** scales much further than one imagines. Extract a service only when real pain appears (independent scaling, independent team, incompatible stack).
- **Postgres + extensions** (Citus, TimescaleDB) sustain a whole startup up to hundreds of GB.
- **Self-host VPS → managed cloud → k8s** is the natural progression; skipping k8s for a 100-user app is overkill.
- **Tests** grow with the product logic. Start with unit tests for every new behavior (TDD); add integration; e2e last, on the critical path.
- **Observability**: structured logs from day 1; RED metrics when deploys are frequent; traces when distributed.

## 1. Levels S3 and S4 of the size matrix

### Level S3: Mid-size product / scale-up (8-30 devs, multiple teams)
**Add to S2:**
- `bigtech:tech-lead` per squad
- `bigtech:engineering-manager` per area
- `bigtech:scrum-master` or distributed agile across the teams
- `bigtech:ux-writer` separate
- `bigtech:accessibility-specialist` if client-facing
- `bigtech:i18n-l10n-specialist` if multi-locale
- `bigtech:data-engineer` + `bigtech:data-scientist` if there is analytics / ML
- `bigtech:mobile-engineer` if there is an app
- `bigtech:compliance-legal` if regulated
- `bigtech:engineering-manager` handles the team's growth and mentoring

### Level S4: Enterprise / regulated / multi-team (30+ devs)
**Full squad.** Include:
- `bigtech:ml-engineer` if ML in production
- `bigtech:engineering-manager` formal per area, with a team mentoring/coaching track
- `bigtech:embedded-firmware-engineer` if hardware is involved
- `bigtech:hardware-engineer` if hardware is involved
- Full process, robust docs, active compliance, mature observability
