---
name: bigtech
description: 'Assembles C-level agent team (constellation) to run a project like a bigtech. Invokes Cósimo (Chief of Staff), classifies project SIZE (porte), picks pipeline VARIANT (anti over-engineering), returns ACTIVATION MAP: which C-levels and operational agents to turn on, in which of 12 phases. Optionally dispatches active C-levels. BUSINESS and LEADERSHIP layer (product, marketing, sales, legal, finance, release); hands engineering execution to /bigtech:proj_software. Use when user says "montar o time", "organizar como bigtech", "qual pipeline e quais agents", "quem lidera isso", "classificar o porte", "estruturar a empresa do projeto", or invokes /bigtech:bigtech. Pure engineering SDLC without business layer: /bigtech:proj_software. Outputs in pt-br.'
argument-hint: "[caminho ou descrição do projeto] [--porte early|scale|bigtech] [--dispatch]"
allowed-tools: [Read, Grep, Glob, Bash, Agent, TodoWrite]
---

# bigtech: assemble the C-level constellation via Cósimo

Materializes the organization described in the plugin's governance and leadership manuals (`ORG`, `pipeline_release_1.0`, `lideranca_pipeline_release`). This skill operates at the **company layer** (C-levels + the 12-phase product pipeline). Engineering execution (phases 4 to 9) is delegated to `/bigtech:proj_software`, which allocates the operational engineering agents by level S0-S4.

> **Access to the manuals.** The absolute path of `docs/` is injected into the session context by the docs-bootstrap (`SessionStart` hook). This skill is loaded from a known directory, so it can also read the manuals by relative path (from `skills/bigtech/`): governance in `ORG` (`${CLAUDE_PLUGIN_ROOT}/docs/house/ORG.md`), pipeline in `pipeline_release_1.0` (`${CLAUDE_PLUGIN_ROOT}/docs/house/pipeline_release_1.0.md`), leadership in `lideranca_pipeline_release` (`${CLAUDE_PLUGIN_ROOT}/docs/house/lideranca_pipeline_release.md`). If the path is not in the context, locate it via Glob `**/bigtech:bigtech/docs/**/<NOME>.md`.

> **Golden rule (anti-over-engineering):** Cósimo decides the size of the team. Architectural size = `early | scale | bigtech` (floor **early**). Headcount/capacity **does not** define size. In early, most C-levels stay dormant. Calibrate by complexity, criticality and scale.

Arguments received: $ARGUMENTS

> **Deprecated alias:** `--porte solo` is accepted and normalized to `early` (with a warning to the user). Do not write `porte=solo` in new markers.

---

## 0. Signal collection (mandatory before Cósimo)

Gather the context. If something is missing, ask at most 1 to 3 critical items.

| Dimension | Question |
|---|---|
| Complexity / criticality | Low (small scope, personal use) / Medium (PMF, first users) / High (multi-product, compliance, scale): **this** guides the size, not the number of people |
| Human capacity (note, not size) | 1 person / small team / medium team / large org: capacity only; **does not** become a `--porte` value |
| Stake | Personal / Internal / External customer / Critical (financial, health, life) |
| Compliance | None / Basic LGPD / Regulated (PCI, HIPAA, ANVISA, BACEN) |
| Personal data / PII | No / Yes (raises the bar for Narciso and Cláudio) |
| Business model | No revenue / B2C / B2B / open source / internal |
| Type | CLI / web / mobile / desktop / service / lib / firmware |

If there is a project in the CWD, read the project's `CLAUDE.md`, `TODO.md` and `README` to infer signals before asking.

---

## 1. Invoke Cósimo (Chief of Staff)

Dispatch the agent `bigtech:cosimo-chief-of-staff` (Agent tool, subagent_type `bigtech:cosimo-chief-of-staff`) passing the collected signals. Ask it to return the **activation map** in the format below:

```
PORTE: <early | scale | bigtech>
VARIANTE: <Pipeline-Early | Pipeline-Lean | Pipeline-Padrão | Pipeline-Completo>
C-LEVELS ATIVOS: [...]
C-LEVELS DORMENTES: [...]
AGENTS OPERACIONAIS: [...]
FASES APLICÁVEIS: [0..12 ou colapsadas]
CERIMÔNIA: <nenhuma | kanban | scrum>
GATILHO DE RE-ROTEAMENTO: <quando re-avaliar o porte>
JUSTIFICATIVA ANTI-OE: <por que esse nível e não mais>
```

> **Pass the absolute path of `docs/` in the prompt of the Cósimo task.** Subagents do not inherit the session context (the docs-bootstrap only reaches the main thread and the skills); without the path in the prompt, Cósimo cannot open the governance manuals (`ORG`, `pipeline_release_1.0`, `lideranca_pipeline_release`) that support the size classification. Use the path injected into the session context; if it is not available, resolve it via Glob `**/bigtech:bigtech/docs/` and include the result in the prompt.

If the user passed `--porte`, normalize the deprecated alias (`solo` → `early` + warning) and inform Cósimo as a hint; let it validate against the signals (criticality and complexity override headcount/capacity).

---

## 2. Present the map to the user

Show the activation map in a readable form: table of phase x active C-level, list of operational agents, ceremony, and the anti-OE justification. **Do not dispatch anything yet** without approval, unless `--dispatch` was passed.

Size mapping between the two layers (keep them consistent):

| Size (Cósimo / bigtech) | Pipeline variant | SDLC level (/bigtech:proj_software) |
|---|---|---|
| early (minimalist / small project) | Pipeline-Early | S0 / S1 |
| early (early-stage / PMF) | Pipeline-Lean | S2 |
| scale | Pipeline-Padrão | S3 |
| bigtech | Pipeline-Completo | S4 |

---

## 3. Dispatch (under approval or with --dispatch)

For each **active C-level**, dispatch the corresponding agent (Agent tool) to lead its phases, in parallel when they are independent:

| Pipeline phase | C-level (agent) |
|---|---|
| 0 Ideation, 11 coordination | `bigtech:celso-ceo` |
| 1-3 Discovery/Definition/Design, 12 Post | `bigtech:capitolino-cpo` |
| 4-9 Architecture to Beta (engineering) | `bigtech:caetano-cto` -> **delegates to /bigtech:proj_software** |
| 8 Security | `bigtech:narciso-ciso` |
| 8 Legal | `bigtech:claudio-clo` |
| 2 and 6-12 Data (if active) | `bigtech:candido-cdo` |
| 2, 4, 6-8 and 12 AI as a capability (if active) | `bigtech:caio-caio` |
| 10 GTM | `bigtech:camilo-cmo` |
| 10 Pricing/budget (if active) | `bigtech:confucio-cfo` |
| 10-11 Revenue (if active) | `bigtech:cicero-cro` |
| 6-11 Cross-functional execution | `bigtech:cosmo-coo` |

> **When dispatching each C-level via the Agent tool, include the absolute path of `docs/` in the task prompt.** The subagent does not inherit the session context; without the path it does not open the manuals it needs to decide (governance, execution manuals in `${CLAUDE_PLUGIN_ROOT}/docs/house/`). Pass the `docs/` path from the session context (or resolved via Glob `**/bigtech:bigtech/docs/`) in every C-level task.

Each C-level returns decisions + a delegation map to its operational agents; the main thread dispatches the operational agents (passing the same `docs/` path in each prompt). For the engineering phases, **invoke `/bigtech:proj_software`** instead of re-listing the engineering agents here (DRY).

**Test floor.** Test only product logic. With cloud CI, selective CI is the gate and pre-CI is optional; without cloud CI, selective pre-CI is the gate. No mutation testing, sabotage, audit, re-audit, twin sweep, reviewer question checklist, extra verification script or new local gate. Exception: security, privacy and irreversible deploy. Tests are an enabler/DoD (TDD, shift-left): they run WITH the implementation in Phases 6-7, never after. Audit (Phase 8, `bigtech:internal-auditor`) only enters under the exception, after the code it covers, once and without re-audit; `/bigtech:tab_pendencias` does not inject tests or audits by default. Read `TESTES` (`${CLAUDE_PLUGIN_ROOT}/docs/house/TESTES.md`), `AUDITORIAS` (`${CLAUDE_PLUGIN_ROOT}/docs/house/AUDITORIAS.md`) and `AGILE` (`${CLAUDE_PLUGIN_ROOT}/docs/house/AGILE.md`) (TDD/DoD) before closing the order. Verification is selective (section 6).

---

## 4. Write the size marker

After classifying, write (or return the text to the user, if their rules reserve writing to the repository) the `.bigtech-porte` marker at the project root (one line: `porte=<early|scale|bigtech>` + date + variant). **Never** write `porte=solo` (deprecated alias; if a legacy marker has `solo`, the hooks normalize the reading to `early`). With the marker, the SessionStart hook (`bigtech_porte_reminder.py`) stops reminding about the classification and starts anchoring the operating mode, citing the recorded size. Rewrite the marker when the size changes on re-routing.

## 5. Re-routing

Record the chosen size and the re-evaluation trigger. At each milestone (end of phase, release, change in complexity/criticality, human capacity only as an auxiliary signal, new regulatory requirement), re-invoke `/bigtech:bigtech` or Cósimo to check whether the project went up or down in size, and adjust the constellation. Document the transition in the project's changelog or journal and in the project's own governance; the plugin's manuals are not edited.

## 6. Orchestration, verification and heavy work

### Agent orchestration

- **Querying and reading stay in the session**, without opening an agent; every code change still goes to a specialist agent.
- **The C-level decides and writes the work order, without editing anything.** The order is closed: the files the agent may touch and those it may not, the behavior, the test that proves it, the done criterion, the prohibitions, and "report in up to N lines", with N from 3 to 6.
- **The operational agent delivers the SHA on the branch and stops.** The merge into main is done by an operational agent, and main reviews it. If paused, the agent stops at a clean point: commit of what is green, patch of the rest, and the patch path in the report.
- **Resume the same agent** via SendMessage to continue, correct or unblock its work, instead of dispatching a new one from scratch.
- **User pending items** (decisions and confirmations waiting on the user) **go together in a single AskUserQuestion**, with up to 4 questions and multiSelect, never as a loose text list.
- **"Resolva com clevel"** delegates the decision to the C-level of the domain, and it is marked "a ratificar" (to be ratified) until the user confirms.
- **A single decisions file, append-only:** a new entry at the end, never rewritten; a correction becomes a new entry that points to the previous one.
- **Monitor via the completion notification** of the agent or tool, without short polling.
- **Cheap worktree:** `git worktree add --no-checkout` and, inside it, only the files of the part (sparse-checkout); dependencies already installed come in by symlink, without reinstalling.
- **Before writing the cause of a failure in the briefing**, read the assertion that failed.
- **At the end of the wave, check `/usage` by agent type**, to see where the cost went.

### Selective verification (pre-CI and CI)

Rule of thumb: a verification must not cost more than the change it checks.

- **Runs what the change touches** since the last published version: the tests linked to the files changed through the import graph **and** through the file paths that the tests, and their helpers, cite in text.
- **Security and privacy always run**, whatever the change.
- **Everything runs** when the build, test or publishing tool, configuration or dependency changes, or when there is no previous version to compare against.
- **Stop at the first error and show the time of each step.**
- **With cloud CI, CI stays selective and pre-CI is optional.** Without cloud CI, pre-CI plays that role, with the same rules.

Engineering publishing, one part at a time, follows section 8 of `/bigtech:proj_software` and the agent `bigtech:release-manager`.

### Heavy work on the machine

Build, test suite, browser test and container follow section 11 of [`hardware-resource-limits`](../../docs/principles/hardware-resource-limits.md). Where the `pesado` queue exists, every heavy job goes through it, one at a time on the machine; the queue already reserves cores for the system and applies the memory and process ceiling and the minimum priority, so nothing is added on top. Without the queue, nothing serializes heavy jobs across agents: the fallback only caps each job, with `timeout` and `nice -n 19`. In both cases: publishing first, waiting without a loop, tests without a window on the host under these limits, and isolated windows for anything that opens one. Pass this on in the work order of whoever runs heavy work.

---

## Domain routing and new skills

Besides the C-levels, this skill knows the plugin's domain agents and skills. The catalog of the 71 agents, by domain and with each one's trigger, is in the section "Agent catalog" of the agent `bigtech:cosimo-chief-of-staff`; consult it before routing.

- **Game project:** `/bigtech:proj_jogo` orchestrates game development and allocates the game agents by stage (design, production, art, audio and code). Without a declared game project, they do not enter.
- **Medical-legal case:** `/bigtech:pericia-medica` triggers the quartet (`bigtech:dr-medico-perito`, `bigtech:dr-medico-trabalho`, `bigtech:dr-medico-psiquiatra`, `bigtech:dr-advogado`) according to the nature of the case. Each one also has its own shortcut: `/bigtech:dr-medico-perito`, `/bigtech:dr-medico-trabalho`, `/bigtech:dr-medico-psiquiatra` and `/bigtech:dr-advogado`.
- **Teaching and training:** `/bigtech:learning-designer` (lesson, lesson plan, quiz, rubric).
- **Linux diagnostics:** `/bigtech:suporte-linux`, which collects with `bigtech:linux-diag` in read-only mode.
- **Pending items:** `/bigtech:tab_pendencias` (canonical table; replaces any reference without the plugin prefix).
- **Crash watcher:** `/bigtech:watchcode {--on|--off|--status}`, to watch the journal and the coredumps while agents or the main thread are coding; a crash of the session goes to `bigtech:caetano-cto` for diagnosis, and a crash of another session or of the system becomes a report.
- **Connection with the lid closed:** `/bigtech:manter_ligado {--on|--off|--status|--limpar}`, when the laptop goes into the backpack; it keeps the data connection and saves the session state on low battery (Linux with systemd only).
- **High-fidelity visual design:** `/bigtech:visual-design-director`, for visual design, redesign, rendered mockup and visual spec; it drives the agent `bigtech:visual-design-director`.
- **Agent monitor:** `/bigtech:eficacia --sessao {--off|--status}`, for a tick every 5 minutes that checks whether the agents have stopped; the monitor lives in the session and dies with it.
- **Session effectiveness:** `/bigtech:eficacia {--gerente|--projeto|--status}`, for the most useful work at the lowest spend: a management-only session, a project session that self-manages without blocking on an absent leader, or the effectiveness measure; the watcher is a system timer without a model (Linux with systemd --user only).
- **Autonomous work:** `/bigtech:autopilot {--on|--sleep|--wake|--awake|--yolo|--off|--status}`, also typed as `/autopilot`, the leader's switch for autonomous work in the current project; only the leader types it, so never invoke, send or route to it, and when a request in words asks for it, tell the user to type it.
- **Product marketing:** `bigtech:product-marketing-manager` works under `bigtech:camilo-cmo`; blog, SEO and the editorial calendar stay with `bigtech:content-seo`.
- **People development:** `bigtech:engineering-coach` works alongside `bigtech:engineering-manager`, who keeps promotion and formal performance.
- **Review and narrative:** `bigtech:revisor-textual` (copydesk and canon), `bigtech:narrative-designer` (architecture) and `bigtech:narrative-writer` (final prose).

## Ecosystem integration

- Agent `bigtech:cosimo-chief-of-staff`: the router this skill invokes.
- Skill `/bigtech:proj_software`: engineering SDLC execution (phases 4-9); this skill delegates to it.
- Skill `/bigtech:tab_pendencias`: canonical pending-items table (format of `ORG` (`${CLAUDE_PLUGIN_ROOT}/docs/house/ORG.md`)).
- Canonical docs: `ORG` (`${CLAUDE_PLUGIN_ROOT}/docs/house/ORG.md`), `pipeline_release_1.0` (`${CLAUDE_PLUGIN_ROOT}/docs/house/pipeline_release_1.0.md`), `lideranca_pipeline_release` (`${CLAUDE_PLUGIN_ROOT}/docs/house/lideranca_pipeline_release.md`), and the 5 manuals in `${CLAUDE_PLUGIN_ROOT}/docs/house/`: `CONTRACT` (`${CLAUDE_PLUGIN_ROOT}/docs/house/CONTRACT.md`), `TESTES` (`${CLAUDE_PLUGIN_ROOT}/docs/house/TESTES.md`), `AGILE` (`${CLAUDE_PLUGIN_ROOT}/docs/house/AGILE.md`), `DEPLOY_CHECKLIST` (`${CLAUDE_PLUGIN_ROOT}/docs/house/DEPLOY_CHECKLIST.md`), `AUDITORIAS` (`${CLAUDE_PLUGIN_ROOT}/docs/house/AUDITORIAS.md`).
- Default language: pt-br.

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.
