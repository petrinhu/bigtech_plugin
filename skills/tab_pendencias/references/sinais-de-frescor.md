# Freshness signals (`TAB_*`)

> Contract of the identifiers emitted by the engine `tools/session_signals.py`
> (Phase 6 / TAB-HOOK-001..004 + INTAKE-AGE-1). Read-only, offline, no LLM.
> Consumers: `todo_health.py` and the hook adapter `tools/hooks/tab_pendencias_reminder.py`.

> In the commands below, replace `<skill dir>` with the absolute path of the skill folder, the parent of this `references/` folder.

## Principles

Read-only engine `tools/session_signals.py`; hook adapter `tools/hooks/tab_pendencias_reminder.py`; `todo_health.py` prints the same lines on demand.

1. **Deterministic.** Predicates only read disk/local git; the clock is injectable
   (`now=date`) for tests.
2. **No reordering by the clock (TAB-HOOK-003).** Age/cycles call for **triage**
   (`--drain`), never for an automatic `--reorder`.
3. **Fail-open in the hook.** The adapter always exits 0 and `continue: true`.
4. **One source of rules.** The adapter and health only format; the logic lives in
   `session_signals.collect_signals`.

## Config (`.tab_pendencias.ini` section `[signals]`)

| Key | Default | Use |
|---|---|---|
| `triage_max_cycles` | 2 | the residual ages if `cycles >= N` |
| `triage_max_age_days` | 1 | the residual ages if the age since `since` is >= N days |
| `verification_aging_min_count` | 5 | `TAB_VERIFICATION_AGING` if the count of 🔍 is >= N |
| `verification_aging_min_days` | 7 | or if the count of 🔍 is >= 1 and days without touching the TODO >= N |
| `status_sync_min_commits` | 5 | sync if commits since the last touch of the TODO >= N |
| `status_sync_min_days` | 3 | or days since the last touch >= N |

Read by `todo_lib.load_signals_config(todo_path)`. Absence of the file or of the section
returns the defaults (fail-open). A refused file (a link, FIFO, hard link, another user's
file or one over the 64 KiB cap; since 2.3.14) is not treated as absent: the hook emits the
refusal note instead of signals (see "Output formats").

## Aging predicate (INTAKE-AGE-1)

`todo_lib.residual_is_aged(entry, *, now, max_cycles=2, max_age_days=1)`:

- it only evaluates a residual with a **valid** `[triage ...]`;
- it ages by **OR**:
  - `cycles >= max_cycles` (advances on `--drain`), **or**
  - `(now - since).days >= max_age_days` (advances by the calendar even when nobody
    drains -- closes the liveness failure of the counter that only moves on drain).

User decision (ADR-0002): **hybrid** presentation -- silence while fresh; interruption when
it ages.

## Catalog of IDs

| ID | Active when | Expected action of the thread |
|---|---|---|
| `TAB_TODO_CREATE_REQUIRED` | git repo without a `TODO.md` at the root | `/bigtech:tab_pendencias --create` |
| `TAB_STATUS_SYNC_RECOMMENDED` | there are ⏳ or 🔄 **and** (commits_since_todo_touch >= min_commits **or** days_since_todo_touch >= min_days) | `python3 <skill dir>/tools/todo_sync.py` (cheap; never reorders) |
| `TAB_TRIAGE_REQUIRED` | `classifiable > 0` **or** residual aged **or** pending `inbox/*.md` | `--drain` at the next safe point |
| `TAB_CONCURRENT_INBOX_PRESENT` | count of `inbox/*.md` > 0 | drain of the fallback between sessions |
| `TAB_LEADER_DECISION_AGED` | residual `reason=needs-leader-decision` **and** `residual_is_aged` | present 2-3 options (AskUserQuestion); call the intake again after the decision |
| `TAB_VERIFICATION_AGING` | n_verif >= min_count **or** (n_verif >= 1 and days_since_todo_touch >= min_days) | check the branch's CI and close with ✅ what turned green |
| `TAB_INTAKE_RECOVERY_REQUIRED` | intake journal with orphans (`state != DONE`) | idempotent recovery before a new intake |

### What does **not** trigger `TAB_TRIAGE_REQUIRED`

- only **fresh** `needs-leader-decision` items (low cycles and recent since), even if
  there are 5+ (ADR-0002 F9: a `inbox_count >= 3` breaker with user residuals becomes
  permanent noise);
- a table with only ⏳/🔄 and no INBOX/classifiable/aged/concurrent (that is
  `TAB_STATUS_SYNC_RECOMMENDED` if the commit/day lag matches).

## Routing by hook event (TAB-HOOK-005)

The same adapter is wired to **two** harness events (`SessionStart` and
`UserPromptSubmit`). Each signal is emitted on **exactly one** of them -- the partition is
exhaustive and disjoint over `SIGNAL_IDS`, guaranteed by a test. A signal on both would repeat
the same message to the user, which is exactly the defect this routing closes.

Criterion: **repository state** (commit granularity, day or drain cycle) goes to
`SessionStart`, because re-evaluating on every prompt only generates noise; **turn-reactive**
(what another session/agent produces while this one runs, and whose expected action happens
within the turn) goes to `UserPromptSubmit`.

| ID | Event | Why |
|---|---|---|
| `TAB_TODO_CREATE_REQUIRED` | `SessionStart` | only changes when someone creates the `TODO.md` |
| `TAB_STATUS_SYNC_RECOMMENDED` | `SessionStart` | lag in commits/days, not in prompts |
| `TAB_TRIAGE_REQUIRED` | `SessionStart` | "planning a `--drain`" is a once-per-session decision; the fast part (`inbox/`) has its own per-turn signal |
| `TAB_LEADER_DECISION_AGED` | `SessionStart` | ages in days/drain cycles |
| `TAB_VERIFICATION_AGING` | `SessionStart` | count of 🔍 + days without touching the table; wave planning |
| `TAB_INTAKE_RECOVERY_REQUIRED` | `SessionStart` | orphan in the intake journal; user decision of 19/08/2026 (note below) |
| `TAB_CONCURRENT_INBOX_PRESENT` | `UserPromptSubmit` | `inbox/*.md` is written by ANOTHER session while this one runs |

### Note: `TAB_INTAKE_RECOVERY_REQUIRED` (decided on 19/08/2026)

This signal fits both readings of the criterion. The orphan **is** durable state of the
repository -- the journal survives the end of the session -- but it can also **be born in the
middle of a session**, when an intake dies between the write-ahead and the integration. The first
implementation put the signal on `UserPromptSubmit` following the second reading, contrary to the
letter of the campaign plan
(the historical campaign plan of 2026-08-16, not kept in this repository; tick 3 of the final
review, which assigns the detection to `SessionStart`; the write-ahead journal is described in
`intake-e-inbox.md`, section `--add`, and in `../tools/intake_journal.py`).

**The user decided on `SessionStart`**, aligning the code with the plan. Tie-breaker: **zero
repetition** to the user. **Trade-off accepted and explicit:** an orphan created in the middle of
a session **only appears in the next session**. Recovery remains available at any time through
`todo_health.py`, which prints the same `TAB_*` lines on demand, without depending on the hook.

### `hook_event_name` absent or unknown

- **Absent/empty** (manual invocation, third-party harness, truncated payload) -> assumes
  `SessionStart`. It is the side that **does not repeat** (assuming `UserPromptSubmit` would emit on
  every turn, the original defect), and it is the informational set for a manual consumer. Emitting
  nothing would leave the hook indistinguishable from "no active signal".
- **Unknown** (`PreToolUse`, `Stop`, a future name) -> matches no key and **emits nothing**. An event
  for which nobody designed the content deserves silence, not noise.
- Comparison **case-insensitive**, with `strip()`.

### Deduplication per session

Only on the per-turn event (`UserPromptSubmit`): a signal with the **same reasons** does not repeat
in the same `session_id`. If the fact changes (`inbox_files=1` -> `inbox_files=2`), the signal is
emitted again -- dedup never silences new information.

- State: one JSON file per session in a private user directory (`$XDG_RUNTIME_DIR/tab_pendencias_hook_state`,
  or `~/.cache/tab_pendencias_hook_state` without it), created with mode 0700 and refused if it is a
  symlink, owned by someone else, or writable by group or others. **Never** `tempfile.gettempdir()`
  (/tmp is shared between users) and **never** inside the user's repository. The `session_id` becomes
  a hex digest (no path traversal); atomic write via `os.replace`; cleanup by a 7-day TTL and a file cap.
  On Windows (since 2.3.14) the state folder must be inside the user profile; outside it, it is
  refused with reason `modo` and dedup falls back to emitting (fail-open).
- `SessionStart` is **not** deduplicated on purpose: it fires a few times per session and each firing
  (`startup`/`resume`/`clear`/`compact`) follows a context reset -- suppressing it there would erase the
  injection exactly when it matters most.
- Without a `session_id`, or with unreadable state: **fail-open**, emits.

## Output formats

- **Prose** (`format_human`): one line per active signal, starting with the signal ID:
  `TAB_ID: text (reasons)`.
- **Hook adapter**: JSON `{"continue": true, "hookSpecificOutput": {...}}`, with the prose in
  `hookSpecificOutput.additionalContext`. It emits only the prose line; with no active signal, it does
  not emit `hookSpecificOutput`. The machine line (`format_machine`) is for the `todo_health.py` CLI,
  which does not go through the hook.
- **Refusal** (since 2.3.14): when the I/O module refuses a file of the repository that the
  engine reads (`TODO.md` or `.tab_pendencias.ini`, for example), `additionalContext` carries only
  `tab_pendencias: <file> recusado (<reason>); sinais deste repo suspensos nesta sessao.` In a
  repository that cannot be verified, the adapter emits no signal (`{"continue": true}`).

## Boundaries

- It does not call `run_intake`, WSJF, an LLM or the network.
- It does not write `TODO.md` nor mutate the journal.
- It does not imply a full reorder: time/age -> triage, not blind reordering.
