---
name: tab_pendencias
description: 'Use whenever user asks to create/show/update pending-work table, plan steps, order backlog, says "o que falta" or "em que ordem fazer", asks to audit table (--audit), apply mechanical auto-fix (--fix), capture new item (--add), drain residual INBOX (--drain), or invokes /bigtech:tab_pendencias. Creates and manages ORDERED pending-work/planning table to minimize rework. On --create (and --reorder) orchestrates agent team (Cosmo/COO coordinates bigtech:software-architect + bigtech:tech-lead + bigtech:product-manager + bigtech:engineering-manager + bigtech:scrum-master) to sequence by dependency (topological) and value (WSJF), with "Onda" column flagging equal-value steps that can run in parallel. --create adds a single lean CI item (CI-ENXUTO) and no row per test or audit type; --add_tests_audit adds those on request. Arguments: --create, --reorder, --show, --main, --add_tests_audit, --audit, --fix, --add, --drain. Outputs in pt-br.'
argument-hint: --reorder | --create | --show | --main | --add_tests_audit | --audit | --fix | --add | --drain
allowed-tools: [Read, Write, Edit, Glob, Grep, Agent, TodoWrite, AskUserQuestion, "Bash(python3 ${CLAUDE_SKILL_DIR}/tools/*)"]
---

# tab_pendencias

Creates, orders and shows planning tables. Its differentiator: the table comes out **ordered top to bottom in the execution order that minimizes rework**, with the **Onda** column marking steps of equal value that can run in parallel.

The user invoked with: $ARGUMENTS

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over this plugin's manuals, agents and reminders in any conflict. Where they diverge, follow the user's.

Output language: pt-br.

## Invocation without argument

- "mostrar pendências" / "o que falta" / "em que ordem" → `--main`
- "tabela completa" / "histórico" → `--show`
- "criar tabela" / "planejar passos" → `--create`
- "reordenar" / "minimizar retrabalho" / "sequenciar" → `--reorder`
- "acrescentar testes" / "adicionar auditoria" / "faltam testes" → `--add_tests_audit`
- "auditar a tabela" / "achar defeito na tabela" / "checar integridade do TODO" → `--audit`
- "corrigir a tabela" / "aplicar auto-fix" / "consertar pipes/duplicatas" → `--fix`

Read the reference before the first use in the session (there, `<skill dir>` is `${CLAUDE_SKILL_DIR}`):

- `--drain`, `--add`, `DISCOVERED_WORK`, `inbox/*.md` (CLI, judgments schema `integrate` / `split` / `keep`, routes, lock): [intake-e-inbox](references/intake-e-inbox.md).
- `--audit`, `--fix` (checks, flags, plan): [audit-e-fix](references/audit-e-fix.md).
- `--create`, `--reorder`, `--add_tests_audit`, a new item that may call for a reorder, or reordering by hand (method, WSJF scoring, team, steps, `CI-ENXUTO`, registration in `CLAUDE.md`): [criar-e-reordenar](references/criar-e-reordenar.md).
- A `TAB_*` signal: [sinais-de-frescor](references/sinais-de-frescor.md).
- Converting or adapting an existing `TODO.md`, or the reasons behind the schema: [frescor-da-tabela](references/frescor-da-tabela.md) (§5 to §5.3).

## `--show` / `--main`

- **`--show`**: locate `TODO.md` at the root; if it does not exist, ask the user (there is no alternative source). Show the **complete** table, including `✅`.
- **`--main`**: same location, **filter out** `✅`. Show only ⏳ 🔄 🟡 💡 🎨 🔍, preserving the order (Onda) of the pending items.

### `--drain` (TAB-INBOX-004)

Operates **only** on the residual `## INBOX` section of `TODO.md` (`tools/todo_intake.py --drain`). A classifiable item with no judgment is not guessed: dry-run lists it and exits `2`; `--apply` without `--judgments-json` exits `1`. `needs-leader-decision` **never** auto-integrates; it only ages. Post-condition of a green apply: `classifiable_inbox_count == 0`.

### `--add`

Entry of a new item into the intake pipeline (ADR-0002). Engine `tools/todo_intake.py` (offline, stdlib, **no LLM**). Fixed boundary: **the agent judges** (prose, impact, authority) and fills in boolean flags; **the core does not infer from prose**, it only classifies by flag and writes. Cascade, first match wins: `DUPLICATE` -> `NEEDS_TRIAGE` -> `NEEDS_LEADER_DECISION` -> `FULL_REORDER` (foundation) -> `LOCAL_INTEGRATION` (L0) -> `SCOPED_REORDER` -> `FULL_REORDER` (default); never put L0 in the INBOX out of convenience.

Full reorder is not automatic (anti-noise): when the route is `FULL_REORDER`, present the user, with a recommendation, the options **append only** or **reorder everything** and wait for the user to decide, before any `--apply`; it reorders only on an explicit command.

Gates that abort `--apply` without writing: a dirty working tree of `TODO.md`; a residual INBOX with a **classifiable** item (`classifiable_inbox_present` -- drain first); an equivalence outside the subgraph that is violated (`scoped_equivalence_failed`). The `Status` of a pre-existing row never changes.

### Agentic flow of `--add` (agent judges, engine persists)

Subagents and workers **do not edit `TODO.md`**: they return the `DISCOVERED_WORK` block (`source_item` / `description` / `evidence` / `known_dependencies` / `blast_radius`) and the main thread converts it with `tools/intake_agent_bridge.py` (stdlib, no LLM) and calls intake.

Independent sessions and worktrees write to `inbox/*.md` via `tools/concurrent_inbox.py`, never to the table; `--drain` neither reads nor deletes those files.

## `--audit`

Structural audit of the `TODO.md` itself (`tools/todo_audit.py`): offline, no LLM or network, without orchestrating an agent. **Always read-only** -- no path opens `TODO.md` for writing nor mutates git state. `--output` is the only possible write, and it is **blocked (`exit 1`) if it resolves to inside the audited repository**.

Fixed exit codes; no check invents another: `0` = ok and zero findings; `1` = execution error; `2` = ok and there are 1+ findings, **of any severity, including COSMETICO only** (that is why automation filters by severity in the report, never by exit code). A CRITICO finding is **never** truncated by `--max-per-check`, and whatever was left out is always counted and declared ("no silent caps"). The `casa` profile is **additive, never a substitute** (14 core checks + 3 house checks); under `core`, each `casa` check is declared as not run, never silenced.

Since 2.3.14 the audit never consults the remote (CHK-09 claims about the remote come out as COSMETICO "nao verificavel", in any repository), and a repository that cannot be verified safely exits `1` with `Repositorio git nao pode ser verificado com seguranca: nao verificavel: <motivo>.`

### `--fix` (`tools/todo_fix.py`)

Applies **only** the two mechanical, byte-preserving classes of the real scope: `escapar_pipe_cru` (CHK-02) and `remover_fragmento_duplicado` (CHK-01). **Never** changes `Status`, never reorders, never touches branch or commit. **Default is dry-run**; `--apply` is confirmed **class by class**, never by an implicit global "yes". Mandatory precondition: a clean `TODO.md` working tree (dirty, or no resolvable git repo, aborts with `exit 1` without touching the file). Writing is always atomic, with a round-trip proof before `os.replace`; a fix whose position the engine cannot locate unambiguously is shown in the plan as **not applicable** -- the engine never writes by guessing. Fixed rule: every `--audit` ends by suggesting the `--fix` with what it would do.

## Canonical file

**The table is always `TODO.md` at the root of the project.** It is the only valid location. Every read and write goes to `TODO.md`. If it does not exist, create it without asking. Never use `PLANNING.md` as the destination.

## Freshness: keeping the table alive during the sprint

To keep the table from rotting during the sprint, ALWAYS separate two operations of opposite nature (canonical detail in `references/frescor-da-tabela.md`):

- **Sync status** (cheap, frequent, at commit): when closing work, touch the `Status` column of the item in the SAME PR, using the ID the project ALREADY has (do not renumber). Delivered implementation becomes `🔍 Pendente verificação` (NEVER `✅` directly); `✅ Concluído` comes when the branch's CI closes green (with cloud CI, the selective CI is the gate and the pre-CI is optional; without cloud CI, the selective pre-CI is the gate). **Marking a status never triggers the agent team.**
- **Reorder** (expensive, rare, a judgment call): only via `--reorder`, and only when a prioritization input changes (new dependency, an item became urgent, INBOX not empty). Never when time passed, in a loop, or on a continuous monitor.

The mechanical part (status sync) has LOCAL, deterministic executors, **offline, with no agents or LLM** (they run outside this skill, in the project's own repo that uses the skill): `python3 ${CLAUDE_SKILL_DIR}/tools/todo_sync.py [--apply]` advances delivered items `⏳`/`🔄` → `🔍` from the IDs cited in commits (never `✅`, never reorders); `python3 ${CLAUDE_SKILL_DIR}/tools/todo_health.py` reports items stuck in `🔍`, the INBOX, and adherence.

### INBOX (exception queue -- not a normal queue)

The residual **INBOX is NOT** the normal discovery queue: new work goes to intake (`--add`), and only the ambiguous or unauthorized becomes a residual `[triage ...]`, without Onda or WSJF. Prohibitions that always apply, without opening the reference: workers and subagents **do not** write to the INBOX (they return `DISCOVERED_WORK` and the main thread calls intake); INBOX conflicts are always resolved by **union, NEVER by discarding a line**; an **aggregator hub** uses no INBOX and no manual marking (it is a derived view -- `references/hub-agregador.md`); and `--drain` operates only on the `## INBOX` section of `TODO.md`, never on the `inbox/*.md` files.

### Freshness signals (`TAB_*`)

An emitted `TAB_*` signal is a **mandatory action of the main thread**, never a passive reminder -- and none of them authorizes reordering by the clock.

## Canonical schema (10 columns)

```markdown
| WSJF | ID | Onda | Grupo | Descrição Técnica | Prioridade | Pré-requisito | Dificuldade | Status | Estado Auditado |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
```

The order of the rows (top to bottom) IS the recommended execution order. The `Onda` column groups parallelizable steps.

### Canonical file order (INBOX before, table last)

The `TODO.md` has this order, top to bottom -- a FORM contract, normative detail in `references/frescor-da-tabela.md` §5:

1. line 1: the `#` title of the file;
2. free preamble (prose, legend, criteria, assembly notes);
3. section **`## INBOX (...)`** -- the exception queue, **before** the table;
4. (optional) more free prose or sections;
5. **the canonical table**;
6. **EOF right after the last table row** -- nothing comes after it.

**ONE table in the file, and only one** -- no qualification: **any second `|...|` block is a violation**, whether or not it has a `Status` column. Legend, matrix, summary, index, count and scoring go in **bullets or lists**, never in an auxiliary table. Also forbidden: **a blank line inside the table** -- in Markdown it ends the table right there (and starts a new block).

**One checklist table per PROJECT**, and it lives in `TODO.md` (contract §5.0.1): no other file in the project carries a work queue (`TODO_ARCHIVE.md`, `AUDIT_FIND.md`, `PLANO.md` with a `Status` column).

**File shape (the house model, detail in `references/frescor-da-tabela.md` §5.2):** the **line 1** declares the structure in one line (`> **ESTRUTURA CANÔNICA DO ARQUIVO — NÃO QUEBRAR A TABELA:** ... **EOF** ... **Proibido:** segunda tabela; linha em branco **dentro** da tabela ...`), before the `#` title. The table has its own heading **`## TABELA UNIFICADA`** right above it (the name carries the rule: unified means only one). Checklists, summaries and reference material go in **bullets in the header**, never in a table, so the file keeps one `|...|` block. **WSJF is the exception:** the **calculated value of each item lives in the `WSJF` column**, the first column of the table, and **not** in a bullet in the header.

**Compatibility:** a file in the **legacy** layout (INBOX after, or any text after the table) stays **valid for READING**, with a warning (`todo_lib.legacy_layout_warning`); the items and entries read are the same. **Writing and creation always use the new order.** Mechanical, idempotent, byte-preserving conversion: `python3 ${CLAUDE_SKILL_DIR}/tools/todo_migrate_inbox.py --check` (diagnose; exit 2 = legacy), then `--apply` (convert).

### Values per column

- **Onda**: `W1`, `W2`, `W3`, ... (execution wave). Items in the same Onda do not depend on each other and have comparable value: **they can run in parallel (equal value)**. `—` for completed items or items outside the flow.
- **Prioridade**: Alta / Média / Baixa.
- **Pré-requisito**: `—` (none) or ID(s) that must be completed first (e.g. `F1.4`, `F2.1, F2.2`).
- **Dificuldade**: Alta / Média / Baixa (qualitative shortcut for Job Size in early WSJF; the engine uses the fibonacci scale `1,2,3,5,8,13,20`).
- **Status**: symbol + text.

| Status | Meaning |
|:---|:---|
| ✅ Concluído | done |
| 🔄 Em andamento | in progress |
| 🟡 Parcial | partly done |
| ⏳ Pendente | not started |
| 💡 Decisão tomada | approach defined, implementation later |
| 🎨 Pendente design | waits for spec or brainstorm |
| 🔍 Pendente verificação | implemented, waits for validation |
| ⛔ Bloqueado | stopped by an external cause; does not move until the cause is gone |
| ❌ Reprovado | delivered, went through adversarial review and FAILED; returns to the queue with the reason in the Description |
| 🚫 Cancelado | decided not to do it; nothing was delivered and it is not in the queue |

`❌ Reprovado` ≠ `🔍 Pendente verificação` (this one means "delivered, nobody has looked yet") and ≠ `⏳ Pendente` (this one erases the information that there was a delivery and a failure). `🚫 Cancelado` ≠ `✅ Concluído` (nothing delivered), ≠ `⏳ Pendente` (not in the queue), ≠ `⛔ Bloqueado` (it will not unblock), ≠ `❌ Reprovado` (nobody tried). None of the three is eligible for mechanical auto-advance (`--sync`/`todo_sync.py` never touches ⛔/❌/🚫).

**Two matching layers.** The canonical layer is the **emoji prefix**: the first non-space character of the cell decides the status, never a word search in the free text that follows. There is also a **legacy textual fallback** (stems `pendente`/`andamento`/`conclu`/`verifica`/`design`) used only for a cell with none of the 10 recognized emojis; it covers 7 of the 10 statuses.

- **Estado Auditado**: `—` (not audited) | `✓` (approved) | `⚠` (with caveats).

> Compatibility: legacy 8-column tables (no Onda) remain valid for `--show`/`--main`. When `--reorder` runs on an 8-column table, the skill adds the Onda column.

## `--create`, `--reorder` and `--add_tests_audit`: limits that always apply

- **Small, simple table** (up to ~8 items, low complexity and few cross dependencies): **do NOT** spawn the team. The thread applies the method itself (topological + WSJF + waves) and writes.
- In a SAFe context (scale-up/bigtech size, defined by Cosimo), do NOT present prioritization without the scoring table that justifies each WSJF (AGILE §17.3 is explicit).
- In early stage the engine accepts the Alta/Média/Baixa labels only as a shortcut for fib 8/5/2 on the candidate; peers only enter with explicit integers; sender `bus` never scores by label; in a small (early) project, WSJF may be qualitative, without the full SAFe ceremony table, respecting the anti-OE rule (anti over-engineering).
- **Unit test (T1) = TDD:** rides WITH the implementation item (written before or alongside the code), guaranteed by the TDD hook (tdd_guard/tdd_runner). **It is not an item** in the table; do not create "write unit tests" as a loose step.
- **Invariant:** never schedule a test or audit before what it covers. If ordering produces that, the dependency is wrong (fix the `Pre-requisito`).
- `--create` adds **one** item, `CI-ENXUTO`. No command adds a row per test type, creates `./TESTES.md` or `./AUDITORIAS.md`, or opens a confirmation question by default; `--reorder`, `--show` and `--main` do not add `CI-ENXUTO` either. Reference catalog: `references/catalogo-testes-auditorias.md`.
- **When to add `CI-ENXUTO`:** the project has or will have product logic and has no selective verification yet. If the table already has `CI-ENXUTO`, or a workflow already runs only what changed, do not repeat it.
- **`--add_tests_audit`:** Dedicated command, only when the user asks: injects the `TST-*`/`AUD-*` items the user picks from the catalog (pruned by stack), and `CI-ENXUTO` under its own rule above; creates `./TESTES.md` and `./AUDITORIAS.md` if they are missing (never overwrites), and reapplies the ordering.
