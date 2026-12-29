# Intake and residual INBOX (`--add` / `--drain`)

> Operational reference for the intake pipeline (ADR-0002), moved from the `SKILL.md`
> on 21/08/2026 to reduce the context loaded on each invocation of the skill.
> The `SKILL.md` keeps the prohibitions and the gates; the detail is here.
> Freshness conventions and the file format:
> [`frescor-da-tabela.md`](frescor-da-tabela.md) (§5.1 covers the residual INBOX from the
> format point of view). `TAB_*` signals:
> [`sinais-de-frescor.md`](sinais-de-frescor.md).

> In the commands below, replace `<skill dir>` with the absolute path of the skill folder, the parent of this `references/` folder.

## INBOX (exception queue -- not a normal queue)

> **History (pre-intake):** older versions of the skill told *every* discovery to go to the
> INBOX "right away" and waited for a human drain or `--reorder`. That became obsolete with the
> intake pipeline (ADR-0002). The residual INBOX is **not** the normal discovery queue.

New work discovered in the middle of a sprint **does not wait for a reorder**: the main thread
calls the **intake** (`--add` / `tools/todo_intake.py`). The cascade decides:

1. **Local (L0)** -- goes into the `TODO.md` right away (append).
2. **Scoped / foundation** -- `SCOPED_REORDER` or `FULL_REORDER`, in proportion.
3. **Duplicate** -- creates no row; cleans up the related residual, if there is one.
4. **Ambiguous / no authority** -- only then does it become a **residual INBOX** (exception
   queue) with the `[triage ...]` metadata, without Wave or WSJF.

Workers/subagents **do not** write to the INBOX: they return `DISCOVERED_WORK` and the
main thread calls the intake (see the section **Agentic flow of `--add` (agent judges, engine persists)**).

- **Location of the residual:** a section **BEFORE the table** of the project `TODO.md`
  (canonical order above; the legacy format -- INBOX after the table -- is still read, with
  a warning):
  ```markdown
  ## INBOX (descobertas não priorizadas)
  - <tentative ID or —>: [triage ...] short description
  ```
- **Concurrency (worktrees/parallel PRs, no common orchestrator):** fallback `inbox/` via
  `tools/concurrent_inbox.py` (one file per discovery). It is not a normal backlog.
  Conflict resolution: **always union, NEVER discard a line**.
- **Drain (residual `## INBOX` section in the `TODO.md`):** prefer `--drain` (classifiable
  with agentic judgment; the residual ages by `cycles` **or** by age in days). `--create` and
  `--reorder` also drain this residual section in the TODO. The engine does **not** read or
  delete `inbox/*.md`.
- **Fallback `inbox/` (concurrent files):** its own flow across sessions --
  `concurrent_inbox.list_pending` / `read_discovery`, then the main thread processes each
  `DISCOVERED_WORK` via bridge+intake. Do not rely on `--drain` to empty the directory.
  `TAB_TRIAGE_REQUIRED` is a **mandatory action** of the main thread (SessionStart/health), not a
  passive reminder. Signals: the section **Freshness signals (`TAB_*`)** and
  `sinais-de-frescor.md`.

> **Two kinds of `TODO.md`:** the **project** one (editable items; item↔commit makes sense;
> this section applies) and the **aggregating hub** (derived counts; do NOT mark by hand nor use
> the INBOX -- regenerate by script; see `hub-agregador.md` and the guard
> `hub_is_derived_readonly`). The freshness convention applies to the project one.

## `--add`

Discovery entry / new item in the intake pipeline (ADR-0002). The mechanical core is
`tools/todo_intake.py` (offline, stdlib, no LLM): it receives a **already judged**
`WorkCandidate` (boolean predicate flags filled in by the caller -- the skill/agent --, the core
does **not** infer from prose) and applies the fixed route cascade.

**Cascade** (first match wins):

1. ID already **in the table** **or** normalized description (strip + collapse whitespace +
   casefold) equal to an item of the table/residual INBOX, with equal acceptance criteria if
   **both** have the field → `DUPLICATE` (creates no row; cleans up the related residual, if
   there is one). Boundary: equivalence **beyond** a normalized string is the agent's judgment
   (no NLP in the core).
2. incomplete fields / nonexistent dep / invalid source → `NEEDS_TRIAGE` (residual INBOX)
3. no authority → `NEEDS_LEADER_DECISION` (residual INBOX)
4. foundation → `FULL_REORDER` (stable top + waves; `--apply` writes)
5. local (L0) → `LOCAL_INTEGRATION` (pure append of 1 line at the end of the table)
6. scoped → `SCOPED_REORDER` (subgraph S; `--apply` writes with equivalence outside S)
7. default → `FULL_REORDER`

Full reorder is not automatic (anti-noise): when the route is `FULL_REORDER`, present the user, with a recommendation, the options **append only** or **reorder everything** and wait for the user to decide, before any `--apply`; it reorders only on an explicit command. Criteria: section
"Reorder trigger" of [`criar-e-reordenar.md`](criar-e-reordenar.md).

Duplicate by **id** does **not** count an id that is only in the residual INBOX: the residual
re-enters the pipeline (e.g. after the user decides). Duplicate by **normalized description**
**does** match the residual. An id that is only in the residual + integration flags → route
L0/SCOPED/FULL, and the core removes the residual line with the same id when writing.

**L0 contract:** zero cells of existing lines change; recoverable marker
`<!-- intake:CANDIDATE_ID -->` in the description (for the journal `recover_orphans`). Write-ahead
journal before mutating (L0/residual/DUPLICATE); `mark_done` after validated write. A clean
`TODO.md` working tree is a precondition of `--apply`. If the residual INBOX has a
**classifiable** item (without a valid `[triage ...]`), the apply aborts with
`classifiable_inbox_present` -- drain-first.

**SCOPED/FULL contract (TAB-ADD-005/006):** `item_id` mandatory; W1 (the Status of pre-existing
lines never changes); FULL does a stable topological sort + waves `W1..` and inserts the
candidate with the intake marker. SCOPED computes the smallest safe subgraph `S` (open deps +
non-done ancestors + descendants + wave peers); if `|S|/n` exceeds
`scoped_reorder_max_fraction` (default 0.5; override via `WorkCandidate.scoped_max_fraction`,
env `TAB_INTAKE_SCOPED_MAX_FRACTION` or `[intake]` in `.tab_pendencias.ini`) **or** `S` touches
more than one `Grupo`, it is promoted to FULL (`promoted_from=SCOPED_REORDER`). Outside `S`, the
raw line of each existing id stays byte-for-byte identical; a violation aborts with
`scoped_equivalence_failed` without writing. SCOPED/FULL build the text in memory **before** the
journal (a cycle/equivalence failure leaves no orphan NEW); journal right before the atomic write.

**After the user's decision (TAB-ADD-007):** a residual `needs-leader-decision` does not stay
parked. The skill/agent (not the Python) presents 2–3 options with trade-offs. When the user
decides, the **thread calls the intake again** with the judgment flags filled in
(`fields_complete=True`, route `local` / `scoped` / `full` / foundation as the case requires,
`authority_ok=True`). The core integrates and **removes from the residual INBOX any line with the
same `item_id`** (other INBOX lines stay; an empty heading may remain). Presenting the options and
collecting the decision is the duty of the skill/agent; stripping the residual is mechanical in the
apply.

**Mechanical use (CLI):**

```text
python3 <skill dir>/tools/todo_intake.py --todo TODO.md \
  --candidate-id cand-1 --item-id F-12 \
  --description "..." --source agent \
  --fields-complete --local
# dry-run (exit 2 if the route would require a write)

python3 <skill dir>/tools/todo_intake.py --todo TODO.md ... --apply
```

Natural-language triggers ("add this to the pending items", "register this feature", "this needs
to go into the TODO") use the same pipeline. The skill fills in the judgment (local/scoped/
foundation/authority/fields) and calls the core; it does not dump an L0 into the INBOX out of
convenience.

## Agentic flow of `--add` (agent judges, engine persists)

Subagents / workers **do not** edit `TODO.md`. They return the discovery in the block:

```text
DISCOVERED_WORK
source_item: <current ID>
description: <discovered work>
evidence: <file:line/test/log>
known_dependencies: <IDs or unknown>
blast_radius: <local/component/system/unknown>
```

The main thread (the only logical writer per orchestration):

1. Reads the block (prose already judged by the agent).
2. Converts it with `tools/intake_agent_bridge.py` (stdlib, **no LLM**):
   `parse_discovered_work` + `judgment_from_discovered` maps `blast_radius` → flags
   (`local`→`is_local`, `component`→`is_scoped`, `system`→`is_foundation`,
   `unknown`→`fields_complete=False`).
3. Or fills in the same flags via the CLI (`--local` / `--scoped` / …).
4. Calls `todo_intake.run_intake(..., apply=True)` -- the engine only **persists** (with
   `TodoWriteLock` before mutating; default timeout 10s).

Boundary: the agent **judges** (prose, impact, authority); the engine **classifies by flags and
writes**. There is no NLP in the core.

## Concurrency and `inbox/` (TAB-CONC)

Within a multi-agent orchestration, **only the `main` alters the table**. Independent sessions and worktrees write to `inbox/*.md` via `tools/concurrent_inbox.py`: it is not a normal backlog, and `--drain` neither reads nor deletes those files. Writing in apply always runs under `tools/todo_lock.TodoWriteLock`.

- **Inside a multi-agent orchestration:** only the `main` changes the table. A subagent returns
  `DISCOVERED_WORK`; the main calls bridge + intake.
- **Independent sessions / worktrees (no common orchestrator):** use
  `tools/concurrent_inbox.write_discovery(root, session_id, slug, body_md)` →
  `inbox/YYYYMMDD-HHMMSS-<session>-<slug>.md`. It is not a normal backlog.
- **Next main session:** if `todo_health` emits `TAB_CONCURRENT_INBOX_PRESENT` /
  `TAB_TRIAGE_REQUIRED` due to `inbox/`, process each file (`list_pending` → `read_discovery` →
  bridge+intake) at the next safe point. `--drain` does **not** consume `inbox/*.md` -- only the
  residual `## INBOX` section of the `TODO.md`.
- **Safe writing:** `run_intake`/`run_drain` in apply acquire `tools/todo_lock.TodoWriteLock`
  (fcntl on POSIX; msvcrt on Windows; fallback exclusive-create with a 120s stale timeout). Lock
  reentrant in the same thread (drain nests intake).

## `--drain` (TAB-INBOX-004)

Operates on the residual `## INBOX` section of the `TODO.md` as an **exception queue**. Engine:
`tools/todo_intake.py --drain`. It does **not** read or delete files in `inbox/` (concurrent
fallback -- see the TAB-CONC section above).

```text
python3 <skill dir>/tools/todo_intake.py --drain --todo PATH
python3 <skill dir>/tools/todo_intake.py --drain --todo PATH --apply
python3 <skill dir>/tools/todo_intake.py --drain --todo PATH --apply --judgments-json PATH
# or --judgments-json -  (stdin) / --json with --drain
```

Behavior:

1. Reads the INBOX via `inbox_entries`.
2. **classifiable** (without a valid `[triage ...]`): dry-run lists it and exits 2; `--apply`
   requires judgment in `--judgments-json` (otherwise exit 1).
3. Residual with a **valid** triage: in apply, increments `cycles` in the metadata;
   `needs-leader-decision` is **not** auto-integrated (it only ages).
4. Judgments (by the id of the INBOX line):

```json
{
  "FIX-RISCO-1": {
    "action": "split",
    "items": [
      {"candidate_id":"...", "item_id":"FIX-RISCO-A", "description":"...",
       "source":"audit", "fields_complete": true, "is_local": true,
       "authority_ok": true}
    ]
  }
}
```

   `action`: `integrate` (1 item), `split` (N items), `keep` (+ `reason` from the triage). After
   integrate/split it removes the original line and calls `run_intake` apply per candidate
   (write-ahead journal per candidate).
5. Post-condition of a successful apply: `classifiable_inbox_count == 0` (otherwise rc=1). The
   TODO working tree is clean at the start of the apply. The count and the strip refer only to the
   bullets of the residual section in the TODO -- `inbox/*.md` stays intact even when the drain is
   green.
6. **Partial success (TAB-DR1, decisao do lider 07/12):** the apply is **not** atomic. What an
   intake already wrote stays written. If an intake fails, the drain stops with rc=1, the lines
   of the sources not yet converted remain in the INBOX as classifiable (zero loss: nothing
   disappears), and a retry with corrected judgments continues from there. The classifiable lines
   judged by the same drain are exempt from the intake's `classifiable_inbox_present` gate, so a
   `keep` line does not block an `integrate` line in the same file; they stay visible to the dedup.
   A `keep` line is converted only after the intakes, so an intake failure leaves it unconverted
   in the INBOX, not lost.
7. **Triage position (TAB-DR2):** the `[triage ...]` block is recognized at the start of the raw
   line (no ID) or right after `ID: `. A `:` in the free text does not change the result. A line
   whose head is not an ID token (spaces, backtick, bracket, `*`, `/`, or a URL) has no ID.
8. **Full keys (TAB-DR3):** the report carries a `judgment_keys: [...]` line (JSON list, the full
   keys of `_judgment_key_for_entry`, no truncation). The `classifiable:` lines still cut the
   description at 60 characters. `--json` with `--drain` still means judgments on stdin. There is no
   flag to emit the report as JSON (leader decision, 2026-12-07): the `judgment_keys:` line is the
   machine-readable part.

Health (`todo_health.py`) consumes `session_signals.collect_signals` and prints the `TAB_*` lines
(see the section **Freshness signals** and `sinais-de-frescor.md`). `TAB_TRIAGE_REQUIRED` =
classifiable **or** residual aged (cycles/age) **or** concurrent `inbox/` -- **not**
`inbox_count>=3` just from fresh leaders. When the trigger is only `inbox/`, the action is the
TAB-CONC flow (list_pending + bridge+intake), rather than: delete the folder after `--drain`. The count of
fresh `needs-leader-decision` is separate; only the aged one emits `TAB_LEADER_DECISION_AGED`
(+ TRIAGE).
