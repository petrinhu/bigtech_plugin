---
name: proj_software
description: 'Orchestrates software life cycle (extended SDLC) in 5 macro-phases, assigning right agents per stage, with anti-over-engineering protection for small projects and escalation track (S0 prototype → S1/S2 early → S3 scale → S4 enterprise). Applies DevSecOps / Shift-Left (cross-cutting security). Game project: /bigtech:proj_jogo; Linux: /bigtech:suporte-linux; pending-work table: /bigtech:tab_pendencias; people: bigtech:engineering-coach. Use IMMEDIATELY when user says "vou criar um software", "começar projeto", "criar app", "novo sistema", "construir [feature/produto]", "estruturar projeto", "como fazer X em produção", "qual fluxo seguir", or invokes /bigtech:proj_software, and when conversation starts new software project without naming a skill. Outputs in pt-br.'
---

# proj_software: SDLC orchestration with an engineering squad

Applies the **5-phase engineering macroflow**, delegating to the right agents. Includes an **anti-over-engineering gatekeeper**, **security shift-left**, and an **escalation track** for when the project grows.

> **Golden rule:** a small project uses few agents in simple phases. Do not invoke the whole squad for a 200-line CLI. ALWAYS calibrate by the size matrix.

> **Test floor.** Tests only for product logic. With cloud CI, the selective CI is the gate and pre-CI is optional; without cloud CI, the selective pre-CI is the gate. No mutation testing, sabotage, audits, re-audits, twin sweeps, reviewer question checklists, extra verification scripts or new local gates. Exception: security, privacy and irreversible deploy. The phase gates below follow this floor. Verification is selective, and release goes out one part at a time (section 8).

## Mandatory reading before allocating the squad

**Before setting the level (S0-S4) and dispatching any agent, read the manuals that come with the plugin.** The absolute path of `docs/` is injected into the session context by docs-bootstrap (the `SessionStart` hook) and, since this skill is loaded from a known directory, the relative Read also works. If the path is not in the context, locate the files via Glob `**/bigtech:bigtech/docs/**/<NOME>.md`. Read the manual relevant to the type of decision **before** closing it:

- **Code standard** (structure, SOLID, commit conventions): `CONTRACT` (`${CLAUDE_PLUGIN_ROOT}/docs/house/CONTRACT.md`).
- **Quality and tests** (test floor, TDD): `TESTES` (`${CLAUDE_PLUGIN_ROOT}/docs/house/TESTES.md`).
- **Agile cadence** (sprint, INVEST, flow metrics): `AGILE` (`${CLAUDE_PLUGIN_ROOT}/docs/house/AGILE.md`).
- **Deploy and rollback** (Phase 5 gates): `DEPLOY_CHECKLIST` (`${CLAUDE_PLUGIN_ROOT}/docs/house/DEPLOY_CHECKLIST.md`).
- **Audit** (only security, privacy and irreversible deploy): `AUDITORIAS` (`${CLAUDE_PLUGIN_ROOT}/docs/house/AUDITORIAS.md`).
- **Architecture principles** (4 layers, anti-over-engineering): [`arquitetura-principios`](../../docs/principles/arquitetura-principios.md).
- **Agile methods** (Scrum + Kanban + escalation): [`agile-methodology`](../../docs/principles/agile-methodology.md).
- **Prohibited anti-patterns** (published commit, force-push, etc.): [`anti-patterns`](../../docs/principles/anti-patterns.md).
- **FOSS tools per agent**: `TOOLING` (`${CLAUDE_PLUGIN_ROOT}/docs/house/TOOLING.md`).

> **When dispatching an agent via the Agent tool, include the absolute path of `docs/` in the task prompt.** Subagents do not inherit the session context (docs-bootstrap only reaches the main thread and the skills); without the path in the prompt, the agent cannot open the manual cited.

---

## 0. Initial calibration (mandatory)

Before invoking any agent, identify:

| Dimension | Question |
|---|---|
| Capacity / engineering team size (a note, not a bigtech size tier) | Prototype 1 person / Small (1-3) / Medium (4-10) / Large (10-50) / Enterprise (50+): maps to S0-S4; the architectural size tier (`early|scale|bigtech`) comes from `/bigtech:bigtech` |
| Stake | Personal / Internal / External client / Critical (financial, health, life safety) |
| Time-to-live | Days / weeks / months / years |
| Compliance | None / light (basic LGPD) / regulated (PCI, HIPAA, SOX) |
| Performance / scale | Low / medium / high / extreme |
| Distribution | Personal self-host / B2C SaaS / B2B / on-prem client / multi-tenant / multi-region |
| Type | CLI / script / web app / mobile / desktop / service / lib / embedded firmware |
| Sharing | Private / open source / commercial product |

If the user did not say: **ask 1-3 critical items, no more**. Most decisions follow from these answers.

---

## 1. Size → agents matrix

Use the **minimum viable**. Each agent adds communication and process overhead.

### Level S0: Script / Prototype (1 person, no deploy)
**Agents:** a single specialist agent (the closest to the stack, e.g. `bigtech:backend-engineer`) implements. The main thread only checks: it reads, measures, verifies, dispatches and reports; it never produces. This rule holds without exception for size, including S0. A lean team remains the goal (1 agent, not a constellation); the main thread is simply not the one typing.
- No PRD, no ADR, no RFC, no elaborate CI.
- No `bigtech:software-architect`: overkill.
- Only: read the problem, write the failing test, write the code, use it.
- **Guardrails:** `superpowers:brainstorming` if requirements are ambiguous; `superpowers:test-driven-development` on all behavior code (declared exception: disposable prototype, one-off script).
- Doc: a minimal README is enough.

### Level S1: Personal app / internal MVP (1-2 people, simple deploy)
**Active agents:** 1 implementing agent (the closest to the stack) + 2-3 specialists on demand. The main thread only checks: it reads, measures, verifies, dispatches and reports; it never produces (without exception for size).
- `bigtech:product-manager` optional (only if requirements are ambiguous)
- `bigtech:software-architect` **only** when a real trade-off exists (choice of database, sync × async)
- `bigtech:qa-engineer` on demand (short test plan, not a full pyramid)
- `bigtech:security-engineer` on demand for an OWASP Top 10 checklist
- No `bigtech:engineering-manager` / `bigtech:scrum-master` / `bigtech:tech-lead` formal
- No separate `bigtech:data-engineer` if there is no analytics
- No separate `bigtech:devops-sre`: the level's implementing agent handles the deploy when dispatched (the main thread does not execute deploys)
- Doc: README + 1-2 ADRs for one-way-door decisions

### Level S2: Small product / early-stage startup (3-8 devs)
**Common active agents:**
- `bigtech:product-manager` (vision/scope)
- `bigtech:software-architect` (one-way-door decisions)
- `bigtech:ux-ui-designer` if there is an interface
- `bigtech:frontend-engineer` + `bigtech:backend-engineer` (implementation)
- `bigtech:qa-engineer` (testing of product logic)
- `bigtech:devops-sre` (basic CI/CD, basic monitoring)
- `bigtech:security-engineer` (light threat model + SAST/SCA in CI + OWASP checklist)
- `bigtech:technical-writer` optional (README + API docs)
- Doc: short PRD, ADRs for important decisions, README + getting-started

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

---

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

**TDD guard (arm it once the project has product code):**
- Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/tdd_init.py" write <project root>` once the project already has product code (for example, at the end of the scaffold, after the first production code and its test exist). Do not run it in an empty root. It creates `.claude/tdd-guard.json` with the preset of the detected language (python-pytest, cpp-ctest, go-test, rust-cargo, node-npm, node-vitest, node-jest, php-phpunit, dotnet-test), an explicit test command and the stack's excludes (declarative UI, OS pass-through adapters, throwaway prototypes, one-off scripts, config and build, assets). It never overwrites an existing file.
- Exit 3: if the root has no product code yet, run it again later without asking. If product code already exists and the stack has no preset, or the root is ambiguous (more than one stack with a preset, for example Cargo.toml plus a package.json with a real test script): ask the user via AskUserQuestion which stack runs the tests, or to write the test command by hand (recommended), or to leave the project without the guard. Do not invent a preset and do not pick a stack by order.
- Do not approve the config yourself, and do not write the trust store. Show the user the exact line and ask them to run it in their own terminal (it needs a TTY and the typed root): `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/tdd_trust.py" approve <project root>`. Until the user approves, the guard stays inactive.
- Commit `.claude/tdd-guard.json` with the project's first commit (`git add -f` when `.claude/` is ignored).
- TDD here means behavior first, in short red-green-refactor cycles inside the slice, only for product logic (domain rules, endpoints, bug fixes), per `TESTES`. Keep the excluded paths declared in the file; widen an exclude only with the reason written next to it.

**Gates:**
- Branch protection with the CI as the merge gate; review points out only what breaks the definition of done
- SAST/SCA clean
- Product-logic test passing in CI (TDD), per `TESTES` (`${CLAUDE_PLUGIN_ROOT}/docs/house/TESTES.md`)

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
- CI/CD pipeline operating (on the project's CI provider)
- Observability (structured logs + metrics + traces)
- Backup + restore drill tested
- Runbook per critical alert
- Postmortem template ready
- Before go, run the checks in `DEPLOY_CHECKLIST` (`${CLAUDE_PLUGIN_ROOT}/docs/house/DEPLOY_CHECKLIST.md`); the 7 phases apply to irreversible deploy: login, permission, token, secret, data deletion, schema and key rotation

---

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

---

## 4. Anti-over-engineering (mandatory gatekeeper)

**Before invoking an agent, ask:**

1. **Is there a real trade-off or is the decision obvious?** An obvious decision needs no agent. A real trade-off calls the specialist.
2. **Does the cost of getting it wrong exceed the cost of calling the agent?** A threat model for a personal offline CLI = overkill. A threat model for a public API = mandatory.
3. **Will the generated artifact be used?** A 30-page PRD for an MVP early/small is never read. A short README is always read. Optimize for the reader.
4. **Is there empirical evidence of the problem?** "It will scale" without data = not a requirement.

### Over-engineering smells

| Smell | Correction |
|---|---|
| Microservices before a modular monolith | Go back to a well-factored modular monolith |
| Event-driven without a real decoupling need | Synchronous + function |
| Cache before measuring latency | Remove; measure; add only when there is real pain |
| Generic abstraction for ONE implementation | Keep the concrete code; extract only at the 3rd occurrence of the same pattern |
| Feature flag for a one-shot change reversible by re-deploy | No flag |
| Kubernetes for a 100-user app | systemd + Caddy + Postgres on a VPS |
| 3 layers of DI / factories without real polymorphism | Direct constructor |
| Custom DSL before YAML/TOML solves it | Standard config |
| Full ORM for 4 simple tables | Direct SQL + 1 light query builder |
| 8 categories of structured logging in a CLI | `print` or a simple logger |

### Anti-over-engineering principles

- **Everything not asked for is over-engineering.** Validate with the user before adding it.
- **3 similar lines > premature abstraction.** Wait for the 3rd occurrence.
- **No optimization without profiling.** The real hot path is rarely where one imagines.
- **No `for the future`.** Build for today; refactor when the future arrives.
- **No feature flag for a simple change.** A flag has a maintenance cost.
- **README + 1-2 ADRs > a 50-page wiki.**

---

## 5. Escalation track (small → large)

Projects grow. Recognize the **signals** and migrate **incrementally**, not big-bang.

### Signals that indicate a level migration

**S0 → S1:**
- It will be used in production / other people will use it
- It needs regular updates / deploys
- The cost of a bug has become non-trivial

**Actions:** introduce basic CI, tests for the critical parts, a proper README, minimal monitoring.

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

---

## 6. Quick templates per level

### S0/S1: one-page PRD
```markdown
# [Produto]
## Problema (1 frase)
## Quem sente isso (1 frase)
## Solução em 3-5 bullets
## Não-objetivos (o que NÃO vai fazer)
## Métrica de sucesso (1 número)
## Riscos top-3
```

### S2+: full PRD
[Invoke `bigtech:product-manager`: full template embedded there]

### S1+: minimal ADR
```markdown
# ADR-NNN: Título
Status: Accepted | Date: YYYY-MM-DD
## Contexto (3-5 linhas)
## Decisão (1-2 linhas)
## Opções consideradas (bullets)
## Consequências (positivas + negativas)
## Reversibilidade: one-way | two-way
```

### S2+: light threat model
```markdown
# Threat Model: [Sistema]
## Assets
## Atores (legítimo + adversário)
## STRIDE por componente principal
## Top 5 riscos + mitigação
```

---

## 7. How to use this skill

1. **Identify the level** (S0-S4) with 1-3 questions if needed
2. **Map which agents** to invoke per the matrix
3. **Arm the TDD guard** when the project has product code (Phase 2, "TDD guard")
4. **Run the phases** with agents only where they add value
5. **Apply security shift-left** proportionally
6. **Check over-engineering smells** before each new agent / layer / abstraction
7. **Recognize escalation signals** and migrate incrementally when they appear
8. **Document one-way-door decisions** in an ADR
9. **Always prefer the right agent** over coding generically: that is the point of this skill
10. **Follow section 8** when dispatching agents, verifying and releasing

## 8. Orchestration, verification and release

### Agent orchestration

- **Consultation and reading stay in the session**, without opening an agent; every code change stays with a specialist agent.
- **The C-level decides and writes the work order, without editing anything.** The order is closed: the files the agent may and may not touch, the behavior, the test that proves it, the definition of done, the prohibitions and "report in at most N lines", with N from 3 to 6.
- **The operational agent delivers the SHA on the branch and stops.** The merge into main is done by an operational agent, and main reviews. When paused, the agent stops at a clean point: a commit of what is green, a patch of the rest and the patch path in the report.
- **Resume the same agent** via SendMessage to continue, correct or unblock its work, instead of dispatching a new one from scratch.
- **User pending items** (decisions and confirmations waiting on the user) **go together in a single AskUserQuestion**, with up to 4 questions and multiSelect, never as loose text lists.
- **"Resolva com clevel"** delegates the decision to the C-level of the domain, and it is marked "a ratificar" (pending ratification) until the user confirms.
- **A single decisions file, append-only:** a new entry at the end, never rewritten; a correction becomes a new entry that points to the previous one.
- **Watch via the end notification** of the agent or the tool, without short polling.
- **Cheap worktree:** `git worktree add --no-checkout` and, inside it, only the files of the part (sparse-checkout); dependencies already installed come in via symlink, without reinstalling.
- **Before writing the cause of a failure in the briefing, read the assertion that failed.**
- **At the end of the wave, look at `/usage` per agent type**, to see where the cost went.

### Selective verification (pre-CI and CI)

Rule: a verification must not cost more than the change it checks.

- **Run what the change touches** since the last published version: the tests tied to the files changed through the import graph **and** through the file paths that the tests, and their helpers, cite in text. A test that opens a file and reads its text does not appear in the import graph; one that reads a file without citing the path runs whenever code or test changes.
- **Security and privacy always run**, whatever the change.
- **Everything runs** when the build, test or release tool changes, configuration or dependencies change, or when there is no previous version to compare against.
- **Stop at the first error and show the time of each step**, to find the step that weighs the most and cut only the waste.
- **With cloud CI, the CI is selective and pre-CI is optional.** Without cloud CI, pre-CI plays that role, under the same rules.

### Cloud CI

- **Concurrency with cancel-in-progress on the same branch:** a new push cancels the old run of the same branch. Never on deploy or release: the deploy workflow and the release tag run do not cancel each other.
- **Dependency cache keyed by the lock file** (`actions/setup-python` with `cache: pip` and `cache-dependency-path` pointing to the dependency file, or `actions/cache` keyed by the lock hash).
- **Docs-only push skips the tests, but the secret scan and the privacy gate always run.** The test job is skipped when the change touches only docs that no test reads as text; the secret and privacy jobs have no such filter. `paths-ignore` on the whole workflow would also skip security.

### Release: one part at a time

- **The version is born only after green.** Verification runs first; the version commit, the tag and the package are created only with it green. If it fails, nothing is committed or tagged. There is no rehearsal that repeats the full verification before the real release; canary and staging from `DEPLOY_CHECKLIST` still apply.
- **One part at a time, in a queue.** Each part is prepared in its own worktree, with its own branch, and main receives the part only at the moment of releasing it. A rejected part goes back alone for fixing, and the queue moves on.
- **History and changelog recorded beforehand.** The release is launched only after confirming that the commit with the version entry exists.
- **No one touches main before reading the confirmation of the previous release**, the line in the log that says it went live.
- **The merge is short and separate.** The check on the previous release runs in one command; the join of the next part, in another, after reading the result.
- **Package** (AppImage, Flatpak, installer) **only at the tag**, never on every push.

### Safe deploy

- **Short smoke test after deploy.** A quick health check in production right after each release. Failure twice in a row: automatic rollback, without waiting for a decision. The first failure only rechecks.
- **A production error becomes a notice to the user.** A new production error is reported at once, with the symptom and the rollback state.
- **Dependabot for security updates.** It opens the update; CI tests it and the user approves before the merge.
- **Feature flag to bring a part up in a limited way, off by default.** A new part is born off and turns on only with the user's approval. Exception to the rule of not using a flag for a simple change: here the flag serves to bring a part up in a limited way.
- **Part branch lasts at most one day.** A part that exceeds one day is split.

### Native build (C/C++, CMake, Qt)

Applies where the project compiles native code; the values are configurable examples.

- **Common compilation cache:** `ccache` in a single folder, shared by all worktrees (`CCACHE_DIR=/var/tmp/ccache`), and build outside the code tree (`cmake -B <pasta de build>`).
- **Selective ctest:** only the targets that depend on the changed files, through the CMake graph. Everything runs when `CMakeLists.txt`, toolchain or preset changes.
- **Qt widget test with `QT_QPA_PLATFORM=offscreen` runs on the host**; only what needs a real window is isolated.
- **Memory ceiling adjustable per project:** linking a large C++ program may need more than the default ceiling.
- **Fast linker** (`mold`) where the project accepts it.
- **Precompiled header** (`target_precompile_headers`) only for stable headers, which almost never change.
- **`-ftime-trace`** (Clang) once before optimizing build time, to measure where it goes.

### Heavy work on the machine

Build, test suite, browser test and container follow section 11 of [`hardware-resource-limits`](../../docs/principles/hardware-resource-limits.md). Where the `pesado` queue exists, every heavy job goes through it, one at a time on the machine; the queue already reserves cores for the system and applies the memory and process ceilings and the minimum priority, so nothing is added on top. Without the queue, nothing serializes heavy jobs across agents: the fallback only caps each job, with `timeout` and `nice -n 19`. In both cases: release first, waiting without a loop, windowless testing on the host with those limits, and whatever opens a window isolated. Pass this on in the work order of whoever runs heavy work.

## Ecosystem integration

- The agents are invoked per the matrix (the full C-level constellation is assembled by the skill `/bigtech:bigtech`). **When dispatching an agent, include in the prompt the absolute path of `docs/`**: subagents do not inherit the session context.
- Skill **`/bigtech:bigtech`**: the BUSINESS/leadership layer (C-levels, 12-phase product pipeline, GTM, release). When a project needs product/marketing/sales/release beyond engineering, start with `/bigtech:bigtech`; it delegates the engineering execution (phases 4-9) back to this skill. The S0-S4 levels here map to the architectural size tiers `early|scale|bigtech` there (S0/S1 ≈ minimal early; S2 ≈ lean early; S3 ≈ scale; S4 ≈ bigtech).
- Skill **`/bigtech:tab_pendencias`**: the canonical pending-items table.
- Game project: this skill does not drive the game cycle; use **`/bigtech:proj_jogo`**, which allocates the game agents (`bigtech:gameplay-engineer`, `bigtech:engine-graphics-programmer`, etc.) per stage.
- Linux machine or service diagnosis: **`/bigtech:suporte-linux`** (collection with `bigtech:linux-diag`, read-only).
- Teaching and training: **`/bigtech:learning-designer`**; engineer coaching: `bigtech:engineering-coach`.
- The CI pipeline is configured by `bigtech:devops-sre` on the project's CI provider.
- Cross-cutting principles: 4 layers, SOLID, TDD and commit conventions are in [`arquitetura-principios`](../../docs/principles/arquitetura-principios.md) and `CONTRACT` (`${CLAUDE_PLUGIN_ROOT}/docs/house/CONTRACT.md`).
- Default language: **pt-br**.

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.
