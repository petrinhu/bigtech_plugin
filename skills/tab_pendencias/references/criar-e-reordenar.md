# `--create`, `--reorder` and `--add_tests_audit`

> Operational reference moved from `SKILL.md` so that the frequent commands fit in the body that comes back after a compaction.
> `SKILL.md` keeps the limits that always apply (section "`--create`, `--reorder` and `--add_tests_audit`: limits that always apply"): read both.

## Ordering method (anti-rework)

Applied in `--create` and `--reorder`:

1. **Topological sort by `Pre-requisito`.** Nothing appears before what it depends on. Breaks a cycle if there is one (and flags it).
2. **Within each topological level, sort by WSJF** (Weighted Shortest Job First): `WSJF = Cost of Delay / Job Size`, where Cost of Delay = business value + time criticality + risk reduction or enablement, and Job Size ~ `Dificuldade`. Highest WSJF first; anti-rework effect: **foundation and one-way-door decisions rise to the top** (getting them wrong is the most expensive rework).
3. **Group into Ondas.** Items in the same topological level, with no mutual dependency and comparable WSJF, form the same Onda (`W1`, `W2`, ...). Flags what is parallelizable (equal value).

### WSJF scoring table (mandatory at scale/bigtech, per [AGILE](../../../docs/house/AGILE.md) §17.3)

(rule kept in `SKILL.md`: scoring table mandatory in a SAFe context)

Issue it together:

```markdown
| ID | Item | Value (1,2,3,5,8,13,20) | Criticality (1,2,3,5,8,13,20) | Risk Reduction (1,2,3,5,8,13,20) | CoD | Job Size (1,2,3,5,8,13,20) | WSJF | Rank |
```

`CoD = Value + Criticality + Risk Reduction`; `WSJF = CoD / Job Size`. Rank = descending WSJF order **within the topological level** (dependency always wins). The engine's scale is the modified Fibonacci `(1,2,3,5,8,13,20)`: the old "1-20" range was only min and max, not a linear scale.

(rule kept in `SKILL.md`: labels as a shortcut and sender `bus`)

### Tests and audits: floor and order

**Test floor.** Tests only for product logic. With cloud CI, the selective CI is the gate and the pre-CI is optional; without cloud CI, the selective pre-CI is the gate. No mutation testing, sabotage, audit, re-audit, twin sweep, reviewer question checklist, extra verification script or new local gate. Exception: security, privacy and irreversible deploy.

- (rule kept in `SKILL.md`: unit test (T1) = TDD, never a table item)
- **CI is one item, `CI-ENXUTO`,** added by `--create` (section "Lean CI item, tests and audits"). Other tests and audits come in only when the user asks (`--add_tests_audit`).
- **When they exist, they go after what they cover:** `TST-*` in an Onda after the implementation; `AUD-*` with `Pre-requisito` = the code and test items it audits, in a later Onda. Each audit runs once; the fix for a finding is checked in CI, with no re-audit.
- (rule kept in `SKILL.md`: **Invariant**, never a test or audit before what it covers)

## `--create` and `--reorder` (orchestrated)

### Anti over-engineering gate (always first)

**Cosimo (Chief of Staff) recommends the assembly approach (in `--create` and `--reorder`):** he classifies the table's complexity (number of items, cross dependencies, criticality) and indicates a direct thread (simple) or orchestrating the team (complex). The choice follows the user's rules and, without a rule of their own, is presented before the team is assembled. Calibrate by size and complexity (see `bigtech:cosimo-chief-of-staff` / [ORG](../../../docs/house/ORG.md)).

- (rule kept in `SKILL.md`: **Small, simple table**: no team) Anti-OE by table complexity, not by "solo" size (there is no solo size: the constellation is always available).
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

## Lean CI item, tests and audits

(rule kept in `SKILL.md`: what `--create` adds and what no command adds)

### The `CI-ENXUTO` item

- (rule kept in `SKILL.md`: **When** to add it)
- **Description, by default (remote repository existing, planned or not yet decided):** "CI enxuto: rodar só o que mudou, texto sem compilar, o menor conjunto de sistemas por envio e a matriz completa no fechamento, reaproveitar a rodada verde no merge; segredo e privacidade sempre; CVE quando muda dependência ou imagem, no ramo principal, na etiqueta e uma vez por dia. Copiar o modelo de `skills/proj_software/templates/ci/` do plugin bigtech."
- **Description, only when the user says the project stays on the machine, or its versioned files already hold real personal data (this one wins, even with a remote; a feature that will collect data does not count):** "Pré-CI enxuto na máquina: rodar só o que mudou, texto sem compilar, uma vez antes de publicar; segredo e privacidade sempre; CVE quando muda dependência e antes de publicar."
- **Fields:** Prioridade Alta, Dificuldade Baixa, in the first Onda where there is already a test to run. `Pré-requisito` = the item that creates that test (with TDD, the first product-logic item), or `—` if there is already a test.

### What the skill suggests

At the end of `--create`, `--reorder` and `--add_tests_audit`, at most one suggestion line, without writing it into the table:

1. **Product logic test:** for an implementation item with a product rule and no planned test, suggest testing that rule inside the item itself (TDD).
2. **Security audit:** when the project touches security, privacy (personal data) or irreversible deploy, suggest an `AUD-SEC` item in an Onda after the code it covers. Irreversible deploy (login, permission, token, secret, deleting data, schema and key rotation) also follows the `DEPLOY_CHECKLIST`.
3. **Old items, `--reorder` and `--add_tests_audit`:** if `TST-T2`, `TST-T5`, `TST-T8`, `TST-T12` or `TST-T15` are still pending, suggest merging them into `CI-ENXUTO`.

### --add_tests_audit

(rule kept in `SKILL.md`: what `--add_tests_audit` does) Idempotent; reports what it did (or "nada a fazer").

### Missing TDD hook

T1 is always out. If the project does NOT have `.claude/tdd-guard.json`, warn once: "TDD nao esta sob hook neste projeto; ative o hook ou inclua testes unitarios manualmente." (does not block). The warning is user-facing output, so it stays in pt-br.

### Non-interactive mode

With no human to answer (e.g. invocation by a workflow or agent), the same rule holds: `--create` adds only `CI-ENXUTO`, when it applies, and the suggestion stays in one line.

## Trigger phrases in the body of `SKILL.md`

(The quoted phrases are the user's own trigger words in pt-br and stay as they are.)

## Registration in CLAUDE.md

When creating or confirming the `TODO.md` in a project, check whether the root `CLAUDE.md` already references `TODO.md`. If not, append the following (without duplicating it). The text is the project's own pt-br section, so it stays as written:

```
## Pendências
A tabela de pendências e planejamento do projeto está em `TODO.md` na raiz (ordenada por execução, coluna Onda marca passos paralelizáveis).
```

## Integration

- Agents: `bigtech:cosmo-coo` (orchestrates), `bigtech:software-architect`, `bigtech:tech-lead`, `bigtech:product-manager`, `bigtech:engineering-manager`, `bigtech:scrum-master`. The constellation is in [ORG](../../../docs/house/ORG.md).
- Manuals: [AGILE](../../../docs/house/AGILE.md) (WSJF, flow, WIP), [CONTRACT](../../../docs/house/CONTRACT.md). Tools per agent: [TOOLING](../../../docs/house/TOOLING.md).
- Output language: pt-br.
