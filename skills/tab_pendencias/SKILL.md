---
name: tab_pendencias
description: 'Creates and manages ORDERED pending-work/planning table to minimize rework. On --create (and --reorder) orchestrates agent team (Cosmo/COO coordinates bigtech:software-architect + bigtech:tech-lead + bigtech:product-manager + bigtech:engineering-manager + bigtech:scrum-master) to sequence by dependency (topological) and value (WSJF), with "Onda" column flagging equal-value steps that can run in parallel. Use whenever user asks to create/show/update pending-work table, plan steps, order backlog, says "o que falta" or "em que ordem fazer", asks to audit table (--audit), apply mechanical auto-fix (--fix), capture new item (--add), drain residual INBOX (--drain), or invokes /bigtech:tab_pendencias. --create adds a single lean CI item (CI-ENXUTO) and no row per test or audit type; --add_tests_audit adds those on request. Arguments: --create, --reorder, --show, --main, --add_tests_audit, --audit, --fix, --add, --drain. Outputs in pt-br.'
argument-hint: --reorder | --create | --show | --main | --add_tests_audit | --audit | --fix | --add | --drain
allowed-tools: [Read, Write, Edit, Glob, Grep, Agent, TodoWrite, AskUserQuestion, "Bash(python3 ${CLAUDE_SKILL_DIR}/tools/*)"]
---

# tab_pendencias

Creates, orders and shows planning tables. Its differentiator: the table comes out **ordered top to bottom in the execution order that minimizes rework**, with the **Onda** column marking steps of equal value that can run in parallel.

The user invoked with: $ARGUMENTS

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over this plugin's manuals, agents and reminders in any conflict. Where they diverge, follow the user's.

---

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

**ONE table in the file, and only one** -- no qualification: **any second `|...|` block is a violation**, whether or not it has a `Status` column. Legend, matrix, summary, index, count and scoring go in **bullets or lists**, never in an auxiliary table. Also forbidden: **a blank line inside the table** -- in Markdown it ends the table right there (and starts a new block). Mechanical reason: reading **stops at the first repeated header**, so everything in a second table with a `Status` becomes invisible to any count, with no error on screen (a backlog of 491 items once showed up as 1); the rule is literal, with no exception for a "harmless auxiliary table", because every extra table is a candidate to be picked by mistake -- a criterion that requires inspecting columns degrades at the first exception.

**One checklist table per PROJECT**, and it lives in `TODO.md` (contract §5.0.1): no other file in the project carries a work queue (`TODO_ARCHIVE.md`, `AUDIT_FIND.md`, `PLANO.md` with a `Status` column). A table in a document that **is not a work queue** (an ADR index with `Status = Aceito`, a route matrix, a count) remains legitimate -- `--audit` (CHK-21) only flags a table with **ID + Status + a status from the closed vocabulary**, and it can be turned off via `.tab_pendencias.ini` (`[audit] checklist_scan = off`).

**File shape (the house model, detail in `references/frescor-da-tabela.md` §5.2):** the **line 1** declares the structure in one line (`> **ESTRUTURA CANÔNICA DO ARQUIVO — NÃO QUEBRAR A TABELA:** ... **EOF** ... **Proibido:** segunda tabela; linha em branco **dentro** da tabela ...`), before the `#` title. The table has its own heading **`## TABELA UNIFICADA`** right above it (the name carries the rule: unified means only one). Checklists, summaries and reference material go in **bullets in the header**, never in a table, so the file keeps one `|...|` block. **WSJF is the exception:** the **calculated value of each item lives in the `WSJF` column**, the first column of the table, and **not** in a bullet in the header. What stays in the header is only the **formula** (how it is computed), under `### Scoring WSJF (reference -- **not** a work table)` with the scope line *"the work status lives only in the single table"*. This is **form**, not reading: a file without these elements stays valid; they make the rule visible inside the file and stop anyone from adding a `Status` column to a reference block.

**Changed on 2026-08-19:** the INBOX used to sit AFTER the table. It moved up because "end of table = end of file" is the invariant that tools and consumer guards rely on to append a row without searching for where the table ends; a section after the table made that invariant false by construction.

**Compatibility:** a file in the **legacy** layout (INBOX after, or any text after the table) stays **valid for READING**, with a warning (`todo_lib.legacy_layout_warning`); the items and entries read are the same. **Writing and creation always use the new order.** Mechanical, idempotent, byte-preserving conversion:

```bash
python3 ${CLAUDE_SKILL_DIR}/tools/todo_migrate_inbox.py --check    # diagnose (exit 2 = legacy)
python3 ${CLAUDE_SKILL_DIR}/tools/todo_migrate_inbox.py --apply    # convert
```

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

**Two matching layers.** The canonical layer is the **emoji prefix**: the first non-space character of the cell decides the status, never a word search in the free text that follows. There is also a **legacy textual fallback** (stems `pendente`/`andamento`/`conclu`/`verifica`/`design`) used only for a cell with none of the 10 recognized emojis; it covers 7 of the 10 statuses. `🟡 Parcial` and `💡 Decisão tomada` are left out, since they never had a recognized pure-text form; `⛔`/`❌`/`🚫` are left out by explicit decision too: the words "bloqueado" and "cancelado" appear often in free notes inside ANOTHER status cell, e.g. `⏳ Pendente (bloqueado até o líder
responder)`, and a stem there would carry the same false-positive risk already fixed for "verificar". Without an emoji, these 3 cells stay `unknown` (CHK-08 flags them, severity IMPORTANTE) rather than risk matching a substring of a free annotation.

- **Estado Auditado**: `—` (not audited) | `✓` (approved) | `⚠` (with caveats).

> Compatibility: legacy 8-column tables (no Onda) remain valid for `--show`/`--main`. When `--reorder` runs on an 8-column table, the skill adds the Onda column.

---

## Freshness: keeping the table alive during the sprint

To keep the table from rotting during the sprint, ALWAYS separate two operations of opposite nature (canonical detail in `references/frescor-da-tabela.md`):

- **Sync status** (cheap, frequent, at commit): when closing work, touch the `Status` column of the item in the SAME PR, using the ID the project ALREADY has (do not renumber). Delivered implementation becomes `🔍 Pendente verificação` (NEVER `✅` directly); `✅ Concluído` comes when the branch's CI closes green (with cloud CI, the selective CI is the gate and the pre-CI is optional; without cloud CI, the selective pre-CI is the gate). **Marking a status never triggers the agent team.**
- **Reorder** (expensive, rare, a judgment call): only via `--reorder`, and only when a prioritization input changes (new dependency, an item became urgent, INBOX not empty). Never when time passed, in a loop, or on a continuous monitor.

The mechanical part (status sync) has LOCAL, deterministic executors, **offline, with no agents or LLM** (they run outside this skill, in the project's own repo that uses the skill): `python3 ${CLAUDE_SKILL_DIR}/tools/todo_sync.py [--apply]` advances delivered items `⏳`/`🔄` → `🔍` from the IDs cited in commits (never `✅`, never reorders); `python3 ${CLAUDE_SKILL_DIR}/tools/todo_health.py` reports items stuck in `🔍`, the INBOX, and adherence. This skill covers **planning** (`--reorder`, judgment); the mechanical sync lives in those scripts. See `tools/README.md`.

### INBOX (exception queue -- not a normal queue)

The residual **INBOX is NOT** the normal discovery queue: new work goes to intake (`--add`), and only the ambiguous or unauthorized becomes a residual `[triage ...]`, without Onda or WSJF. Prohibitions that always apply, without opening the reference: workers and subagents **do not** write to the INBOX (they return `DISCOVERED_WORK` and the main thread calls intake); INBOX conflicts are always resolved by **union, NEVER by discarding a line**; an **aggregator hub** uses no INBOX and no manual marking (it is a derived view -- `references/hub-agregador.md`); and `--drain` operates only on the `## INBOX` section of `TODO.md`, never on the `inbox/*.md` files.

> Route cascade, location and residual bullet format, drain, and the boundary between `## INBOX` and the `inbox/` fallback: [`references/intake-e-inbox.md`](references/intake-e-inbox.md).

### Freshness signals (`TAB_*`)

Read-only engine `tools/session_signals.py`; hook adapter `tools/hooks/tab_pendencias_reminder.py`; `todo_health.py` prints the same lines on demand. An emitted `TAB_*` signal is a **mandatory action of the main thread**, never a passive reminder -- and none of them authorizes reordering by the clock.

> The 7 signals (`TODO_CREATE_REQUIRED`, `STATUS_SYNC_RECOMMENDED`, `TRIAGE_REQUIRED`, `CONCURRENT_INBOX_PRESENT`, `LEADER_DECISION_AGED`, `VERIFICATION_AGING`, `INTAKE_RECOVERY_REQUIRED`) with trigger, thread action, SessionStart/UserPromptSubmit routing and residual aging: [`references/sinais-de-frescor.md`](references/sinais-de-frescor.md).

---

## Ordering method (anti-rework)

Applied in `--create` and `--reorder`:

1. **Topological sort by `Pre-requisito`.** Nothing appears before what it depends on. Breaks a cycle if there is one (and flags it).
2. **Within each topological level, sort by WSJF** (Weighted Shortest Job First): `WSJF = Cost of Delay / Job Size`, where Cost of Delay = business value + time criticality + risk reduction or enablement, and Job Size ~ `Dificuldade`. Highest WSJF first; anti-rework effect: **foundation and one-way-door decisions rise to the top** (getting them wrong is the most expensive rework).
3. **Group into Ondas.** Items in the same topological level, with no mutual dependency and comparable WSJF, form the same Onda (`W1`, `W2`, ...). Flags what is parallelizable (equal value).

### WSJF scoring table (mandatory at scale/bigtech, per [AGILE](../../docs/house/AGILE.md) §17.3)

In a SAFe context (scale-up/bigtech size, defined by Cosimo), do NOT present prioritization without the scoring table that justifies each WSJF (AGILE §17.3 is explicit). Issue it together:

```markdown
| ID | Item | Value (1,2,3,5,8,13,20) | Criticality (1,2,3,5,8,13,20) | Risk Reduction (1,2,3,5,8,13,20) | CoD | Job Size (1,2,3,5,8,13,20) | WSJF | Rank |
```

`CoD = Value + Criticality + Risk Reduction`; `WSJF = CoD / Job Size`. Rank = descending WSJF order **within the topological level** (dependency always wins). The engine's scale is the modified Fibonacci `(1,2,3,5,8,13,20)`: the old "1-20" range was only min and max, not a linear scale. In early stage the engine accepts the Alta/Média/Baixa labels only as a shortcut for fib 8/5/2 on the candidate; peers only enter with explicit integers; sender `bus` never scores by label; in a small (early) project, WSJF may be qualitative, without the full SAFe ceremony table, respecting the anti-OE rule (anti over-engineering).

### Tests and audits: floor and order

**Test floor.** Tests only for product logic. With cloud CI, the selective CI is the gate and the pre-CI is optional; without cloud CI, the selective pre-CI is the gate. No mutation testing, sabotage, audit, re-audit, twin sweep, reviewer question checklist, extra verification script or new local gate. Exception: security, privacy and irreversible deploy.

- **Unit test (T1) = TDD:** rides WITH the implementation item (written before or alongside the code), guaranteed by the TDD hook (tdd_guard/tdd_runner). **It is not an item** in the table; do not create "write unit tests" as a loose step.
- **CI is one item, `CI-ENXUTO`,** added by `--create` (section "Lean CI item, tests and audits"). Other tests and audits come in only when the user asks (`--add_tests_audit`).
- **When they exist, they go after what they cover:** `TST-*` in an Onda after the implementation; `AUD-*` with `Pre-requisito` = the code and test items it audits, in a later Onda. Each audit runs once; the fix for a finding is checked in CI, with no re-audit.
- **Invariant:** never schedule a test or audit before what it covers. If ordering produces that, the dependency is wrong (fix the `Pre-requisito`).

---

## `--create` and `--reorder` (orchestrated)

### Anti over-engineering gate (always first)

**Cosimo (Chief of Staff) recommends the assembly approach (in `--create` and `--reorder`):** he classifies the table's complexity (number of items, cross dependencies, criticality) and indicates a direct thread (simple) or orchestrating the team (complex). The choice follows the user's rules and, without a rule of their own, is presented before the team is assembled. Calibrate by size and complexity (see `bigtech:cosimo-chief-of-staff` / [ORG](../../docs/house/ORG.md)).
- **Small, simple table** (up to ~8 items, low complexity and few cross dependencies): **do NOT** spawn the team. The thread applies the method itself (topological + WSJF + waves) and writes. Anti-OE by table complexity, not by "solo" size (there is no solo size: the constellation is always available).
- **Large, complex table** (many items, cross dependencies, cross-functional): orchestrate the team below.

### Orchestration (large table)

When Cosimo determines "via team", **Cosmo (COO) coordinates the assembly**: the skill (main thread) dispatches the agents in parallel, each with the raw list of items, for its lens:

| Agent | Lens it returns |
|---|---|
| `bigtech:software-architect` + `bigtech:tech-lead` | technical dependency graph + foundation / one-way-door flags |
| `bigtech:product-manager` | Cost of Delay per item (value + urgency + risk) |
| `bigtech:engineering-manager` | Job Size / effort / capacity per item |
| `bigtech:scrum-master` | topological sort + grouping into waves + WIP limit |

Then the skill dispatches `bigtech:cosmo-coo` with the four returns to **consolidate** them into the final table: row order (execution) + Onda column. Cosmo resolves lens conflicts (e.g. high value x unresolved dependency: the dependency wins).

A subagent does not dispatch a subagent: the main thread (the skill) dispatches each agent; the agents return data, and the skill or Cosmo consolidates it.

### `--create` steps

1. Collect the items (from the user; if they come from a document, read it).
2. Ask only the essentials: the path (suggest `TODO.md` at the root) and the project title.
3. Apply the anti-OE gate: **Cosimo recommends the approach** (direct thread vs team) by complexity; the user chooses.
4. Assemble the table, with `CI-ENXUTO` when it applies: direct thread (simple) OR **team coordinated by Cosmo** (complex), per the user's choice.
5. Write `TODO.md` with the 10 columns, rows in execution order, Onda filled in. If there is a residual `## INBOX` section in the TODO, drain it (integrate it and clean the residual). If there are concurrent `inbox/*.md` files, process them in their own flow (`list_pending` + bridge and intake per file); the `--drain`/`--create`/`--reorder` engine does **not** delete those files.

### `--reorder`

Reorders an existing table (same method and gate). Preserves IDs, Status and Estado Auditado; only recalculates the row order and the Onda column. **Drains the residual `## INBOX` section of the TODO**: integrates each discovery into the ordering and removes the residual rows. Files in `inbox/` are **not** emptied by automatic reorder or drain; they require the fallback flow (`list_pending` + the main thread processes `DISCOVERED_WORK` via bridge and intake); useful when new pending items came in or dependencies changed.

### Reorder trigger (proportional to size and impact)

When a NEW pending item comes in, the main thread presents the user, with a recommendation, the options **append only** or **reorder everything**, proportional to the request's size and to the impact on the whole project. **Cosimo (Chief of Staff) recommends the approach** (append only vs reorder) by complexity and impact; when reordering via team, **Cosmo (COO) coordinates the assembly** (dispatches the lenses and consolidates). In case of doubt about impact, Cosmo (COO) recommends.

- **Append only** (no reorder): small item, local scope, creates no dependency on already ordered items, does not touch foundation or one-way-door decisions. Add it to the appropriate Onda (or to the end) and move on.
- **Reorder (`--reorder`, orchestrates the team):** when the new item
  - creates or changes a dependency on existing items, or
  - is foundation or a one-way-door decision (getting it wrong reorders everything downstream), or
  - has cross-module or project-wide impact, or
  - is big enough to change the relative WSJF of several items.

Golden rule: the cost of reordering must be less than the rework it prevents. Full reorder is not automatic (anti-noise): when the criteria above appear, the skill suggests `--reorder` and waits for the user to decide; it reorders only on an explicit command.

---

## Lean CI item, tests and audits

`--create` adds **one** item, `CI-ENXUTO`. No command adds a row per test type, creates `./TESTES.md` or `./AUDITORIAS.md`, or opens a confirmation question by default; `--reorder`, `--show` and `--main` do not add `CI-ENXUTO` either. Reference catalog: `references/catalogo-testes-auditorias.md`.

### The `CI-ENXUTO` item

- **When:** the project has or will have product logic and has no selective verification yet. If the table already has `CI-ENXUTO`, or a workflow already runs only what changed, do not repeat it.
- **Description, by default (remote repository existing, planned or not yet decided):** "CI enxuto: rodar só o que mudou, texto sem compilar, o menor conjunto de sistemas por envio e a matriz completa no fechamento, reaproveitar a rodada verde no merge; segredo e privacidade sempre; CVE quando muda dependência ou imagem, no ramo principal, na etiqueta e uma vez por dia. Copiar o modelo de `skills/proj_software/templates/ci/` do plugin bigtech."
- **Description, only when the user says the project stays on the machine, or its versioned files already hold real personal data (this one wins, even with a remote; a feature that will collect data does not count):** "Pré-CI enxuto na máquina: rodar só o que mudou, texto sem compilar, uma vez antes de publicar; segredo e privacidade sempre; CVE quando muda dependência e antes de publicar."
- **Fields:** Prioridade Alta, Dificuldade Baixa, in the first Onda where there is already a test to run. `Pré-requisito` = the item that creates that test (with TDD, the first product-logic item), or `—` if there is already a test.

### What the skill suggests

At the end of `--create`, `--reorder` and `--add_tests_audit`, at most one suggestion line, without writing it into the table:

1. **Product logic test:** for an implementation item with a product rule and no planned test, suggest testing that rule inside the item itself (TDD).
2. **Security audit:** when the project touches security, privacy (personal data) or irreversible deploy, suggest an `AUD-SEC` item in an Onda after the code it covers. Irreversible deploy (login, permission, token, secret, deleting data, schema and key rotation) also follows the `DEPLOY_CHECKLIST`.
3. **Old items, `--reorder` and `--add_tests_audit`:** if `TST-T2`, `TST-T5`, `TST-T8`, `TST-T12` or `TST-T15` are still pending, suggest merging them into `CI-ENXUTO`.

### --add_tests_audit

Dedicated command, only when the user asks: injects the `TST-*`/`AUD-*` items the user picks from the catalog (pruned by stack), and `CI-ENXUTO` under its own rule above; creates `./TESTES.md` and `./AUDITORIAS.md` if they are missing (never overwrites), and reapplies the ordering. Idempotent; reports what it did (or "nada a fazer").

### Missing TDD hook

T1 is always out. If the project does NOT have `.claude/tdd-guard.json`, warn once: "TDD nao esta sob hook neste projeto; ative o hook ou inclua testes unitarios manualmente." (does not block). The warning is user-facing output, so it stays in pt-br.

### Non-interactive mode

With no human to answer (e.g. invocation by a workflow or agent), the same rule holds: `--create` adds only `CI-ENXUTO`, when it applies, and the suggestion stays in one line.

---

## `--show` / `--main`

- **`--show`**: locate `TODO.md` at the root; if it does not exist, ask the user (there is no alternative source). Show the **complete** table, including `✅`.
- **`--main`**: same location, **filter out** `✅`. Show only ⏳ 🔄 🟡 💡 🎨 🔍, preserving the order (Onda) of the pending items.

### `--add`

Entry of a new item into the intake pipeline (ADR-0002). Engine `tools/todo_intake.py` (offline, stdlib, **no LLM**). Fixed boundary: **the agent judges** (prose, impact, authority) and fills in boolean flags; **the core does not infer from prose**, it only classifies by flag and writes. Cascade, first match wins: `DUPLICATE` -> `NEEDS_TRIAGE` -> `NEEDS_LEADER_DECISION` -> `FULL_REORDER` (foundation) -> `LOCAL_INTEGRATION` (L0) -> `SCOPED_REORDER` -> `FULL_REORDER` (default); never put L0 in the INBOX out of convenience.

Gates that abort `--apply` without writing: a dirty working tree of `TODO.md`; a residual INBOX with a **classifiable** item (`classifiable_inbox_present` -- drain first); an equivalence outside the subgraph that is violated (`scoped_equivalence_failed`). The `Status` of a pre-existing row never changes.

> Contracts of L0, SCOPED and FULL, the duplicate rule, the write-ahead journal, `scoped_reorder_max_fraction`, resuming after a user decision, and the CLI: [`references/intake-e-inbox.md`](references/intake-e-inbox.md).

### Agentic flow of `--add` (agent judges, engine persists)

Subagents and workers **do not edit `TODO.md`**: they return the `DISCOVERED_WORK` block (`source_item` / `description` / `evidence` / `known_dependencies` / `blast_radius`) and the main thread converts it with `tools/intake_agent_bridge.py` (stdlib, no LLM) and calls intake.

> Block format and the `blast_radius` -> flags map: section "Agentic flow" of [`references/intake-e-inbox.md`](references/intake-e-inbox.md).

### Concurrency and `inbox/` (TAB-CONC)

Within a multi-agent orchestration, **only the `main` alters the table**. Independent sessions and worktrees write to `inbox/*.md` via `tools/concurrent_inbox.py`: it is not a normal backlog, and `--drain` neither reads nor deletes those files. Writing in apply always runs under `tools/todo_lock.TodoWriteLock`.

> Per-file processing recipe and lock detail: section "Concurrency" of [`references/intake-e-inbox.md`](references/intake-e-inbox.md).

### `--drain` (TAB-INBOX-004)

Operates **only** on the residual `## INBOX` section of `TODO.md` (`tools/todo_intake.py --drain`). A classifiable item with no judgment is not guessed: dry-run lists it and exits `2`; `--apply` without `--judgments-json` exits `1`. `needs-leader-decision` **never** auto-integrates; it only ages. Post-condition of a green apply: `classifiable_inbox_count == 0`.

> CLI, judgments schema (`integrate` / `split` / `keep`) and the aging cycle: section "`--drain`" of [`references/intake-e-inbox.md`](references/intake-e-inbox.md).

## `--audit`

Structural audit of the `TODO.md` itself (`tools/todo_audit.py`): offline, no LLM or network, without orchestrating an agent. It is **not** part of the section "Lean CI item, tests and audits" above. **Always read-only** -- no path opens `TODO.md` for writing nor mutates git state. `--output` is the only possible write, and it is **blocked (`exit 1`) if it resolves to inside the audited repository**.

Fixed exit codes; no check invents another: `0` = ok and zero findings; `1` = execution error; `2` = ok and there are 1+ findings, **of any severity, including COSMETICO only** (that is why automation filters by severity in the report, never by exit code). A CRITICO finding is **never** truncated by `--max-per-check`, and whatever was left out is always counted and declared ("no silent caps"). The `casa` profile is **additive, never a substitute** (14 core checks + 3 house checks); under `core`, each `casa` check is declared as not run, never silenced.

Since 2.3.14 the audit never consults the remote (CHK-09 claims about the remote come out as COSMETICO "nao verificavel", in any repository), and a repository that cannot be verified safely exits `1` with `Repositorio git nao pode ser verificado com seguranca: nao verificavel: <motivo>.`

> Catalog of the 17 checks (CHK-01..14, CHK-19..21) with severity and profile, flags (`--todo`, `--profile`, `--max-per-check`, `--output`, `-v`) and degradation outside a git repository: [`references/audit-e-fix.md`](references/audit-e-fix.md).

### `--fix` (`tools/todo_fix.py`)

Applies **only** the two mechanical, byte-preserving classes of the real scope: `escapar_pipe_cru` (CHK-02) and `remover_fragmento_duplicado` (CHK-01). **Never** changes `Status`, never reorders, never touches branch or commit. **Default is dry-run**; `--apply` is confirmed **class by class**, never by an implicit global "yes". Mandatory precondition: a clean `TODO.md` working tree (dirty, or no resolvable git repo, aborts with `exit 1` without touching the file). Writing is always atomic, with a round-trip proof before `os.replace`; a fix whose position the engine cannot locate unambiguously is shown in the plan as **not applicable** -- the engine never writes by guessing. Fixed rule: every `--audit` ends by suggesting the `--fix` with what it would do.

> Out of auto-fix by design: consolidating the table (CHK-03/04) and rewriting a claim (CHK-09). Exit codes and plan detail: [`references/audit-e-fix.md`](references/audit-e-fix.md).

## Invocation without argument

- "mostrar pendências" / "o que falta" / "em que ordem" → `--main`
- "tabela completa" / "histórico" → `--show`
- "criar tabela" / "planejar passos" → `--create`
- "reordenar" / "minimizar retrabalho" / "sequenciar" → `--reorder`
- "acrescentar testes" / "adicionar auditoria" / "faltam testes" → `--add_tests_audit`
- "auditar a tabela" / "achar defeito na tabela" / "checar integridade do TODO" → `--audit`
- "corrigir a tabela" / "aplicar auto-fix" / "consertar pipes/duplicatas" → `--fix`

(The quoted phrases are the user's own trigger words in pt-br and stay as they are.)

---

## Canonical file

**The table is always `TODO.md` at the root of the project.** It is the only valid location. Every read and write goes to `TODO.md`. If it does not exist, create it without asking. Never use `PLANNING.md` as the destination.

## Registration in CLAUDE.md

When creating or confirming the `TODO.md` in a project, check whether the root `CLAUDE.md` already references `TODO.md`. If not, append the following (without duplicating it). The text is the project's own pt-br section, so it stays as written:

```
## Pendências
A tabela de pendências e planejamento do projeto está em `TODO.md` na raiz (ordenada por execução, coluna Onda marca passos paralelizáveis).
```

## Integration

- Agents: `bigtech:cosmo-coo` (orchestrates), `bigtech:software-architect`, `bigtech:tech-lead`, `bigtech:product-manager`, `bigtech:engineering-manager`, `bigtech:scrum-master`. The constellation is in [ORG](../../docs/house/ORG.md).
- Manuals: [AGILE](../../docs/house/AGILE.md) (WSJF, flow, WIP), [CONTRACT](../../docs/house/CONTRACT.md). Tools per agent: [TOOLING](../../docs/house/TOOLING.md).
- Output language: pt-br.
