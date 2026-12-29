# Cutover and rollback (TAB-CUT-001..005)

> Product reference. Agnostic to the project. Describes the compatibility window of the legacy
> INBOX, the dogfood criterion, synthetic canaries, before/after metrics and the
> lossless rollback mode.

> In the commands below, replace `<skill dir>` with the absolute path of the skill folder, the parent of this `references/` folder.

## Compatibility window (TAB-CUT-001)

During the migration, the engine **accepts** lines of the INBOX section in the old format
(without a ``[triage ...]`` block):

- **No metadata** (`present=False`): `classifiable=True` by definition
  (ADR-0002 section f). The ``--drain`` dry-run emits the warning
  ``legacy_inbox_line: <id> (sem [triage ...] -- janela cutover TAB-CUT-001)``.
- **Malformed metadata** (`present=True`, `valid=False`): also classifiable; it drains in the next ``--drain`` with judgment.
- **Valid residual** (`valid=True`): stays in the exception queue; it only increments
  ``cycles`` on drain; ``needs-leader-decision`` is not auto-integrated.

It is not necessary to edit all existing ``TODO.md`` files by hand.

**LAYOUT compatibility (LAYOUT-1, 2026-08-19).** The canonical order changed: the
``## INBOX`` section comes BEFORE the table, and nothing comes after it. A ``TODO.md`` in the LEGACY layout (INBOX after) remains
**valid for reading** indefinitely -- no parser rejects it and the items/entries read are the
same --, it only receives a warning (``todo_lib.legacy_layout_warning``). Writing and creation always use
the new order. The conversion is mechanical and needs no manual editing:
``python3 <skill dir>/tools/todo_migrate_inbox.py --apply`` (idempotent, preserves
the table and the INBOX byte by byte).
``--drain`` with ``--judgments-json`` migrates the classifiable lines; after a successful
apply, ``classifiable_inbox_count == 0``.

## Dogfood criterion (TAB-CUT-002)

First in the **product's own** repository:

1. Run ``python3 <skill dir>/tools/todo_health.py`` at the root of the repo.
2. Green criterion: **``classifiable == 0``** in the residual INBOX.
3. In this repo, the legacy residual ``FIX-RISCO`` has already been drained
   (``FIX-RISCO-A/B/C`` in the table; INBOX section empty or only residual with
   valid triage).
4. A new finding during dogfood enters through the new pipeline
   (``DISCOVERED_WORK`` / ``--add`` / residual with triage), never as a loose bullet without metadata.

``classifiable > 0`` is a **metric**, not a generic CI hard fail: it serves as a
cutover canary.

## Canary (TAB-CUT-003)

Do not migrate all projects at once. Choose different profiles with
**synthetic** names (no real project name in the product):

| Canary | Profile |
|---|---|
| `project-small` | short TODO, few waves, no bus |
| `project-large` | large TODO (dozens/hundreds of lines), multiple waves |
| (optional) `project-bus` | bus consumer with `source=bus` messages |
| (optional) `project-multi-session` | concurrent `inbox/` / multiple worktrees |

Per canary:

1. Baseline with ``todo_health.py`` (save the output outside the repo if you want to compare later).
2. Run ``--drain`` dry-run; if there are ``legacy_inbox_line`` entries, plan judgments and apply with a
   clean tree.
3. Repeat the metrics; ``classifiable`` must go to 0; ``items lost`` = 0.

## Before/after metrics (TAB-CUT-004)

Measure per project (``todo_health.py`` covers the mechanical core; the rest is an
operational checklist):

| Metric | Source |
|---|---|
| `inbox_total` | `todo_health` / `todo_lib.inbox_entries` |
| `classifiable` (`inbox_classificable`) | idem |
| `oldest_age_days` (`oldest_inbox_age`) | residual with the oldest `since` |
| `n_items` / `n_verif` / `n_pending` | canonical table |
| `TAB_*` signals | `session_signals.collect_signals` |
| `discoveries_integrated_same_cycle_pct` | journal / operational count |
| `full_reorders_per_10_discoveries` | journal / FULL intake logs |
| `scoped_reorders_per_10_discoveries` | idem SCOPED |
| merge conflicts in TODO | git history of the canary |
| average time discovery -> prioritized item | operational |
| duplicates created | DUPLICATE journal + table |
| **items lost** | **must be 0** (n_before = integrated + remaining + dups) |

Cutover failure (ADR-0002 F7): `duplicates created > 0` sustained, or
merge conflicts materially worse than the pre-migration baseline.

## Rollback (TAB-CUT-005)

If the new intake corrupts the order or loses work:

1. **Stop automatic writing** -- do not run ``--add`` / ``--drain`` /
   ``--reorder`` with ``--apply``; turn off write hooks if there are any.
2. **Preserve** ``.tab_pendencias/journal/`` (or the journal path) and the
   files in ``inbox/`` -- never clear them to "fix" things.
3. **Conservative capture**: only append residual discovery / file in
   ``inbox/``, with no automatic integration into the table.
4. **Never delete candidates** already collected (INBOX line, journal entry,
   file in ``inbox/``).
5. Fix the cause in the product, and repeat the canary on ``project-small`` before
   returning to automatic writing.

Rollback is a **containment mode**, not a permanent restoration of the dependence on human memory to prioritize the queue.

## Gate CUT-11 (checklist)

- [ ] green dogfood (``classifiable==0`` in the product)
- [ ] green canaries (``project-small``, ``project-large``, ...)
- [ ] 0 work lost
- [ ] merge conflicts did not materially worsen
- [ ] same-cycle integration increased vs baseline
- [ ] full reorder did not become routine for a trivial request

## Useful commands

```text
python3 <skill dir>/tools/todo_intake.py --drain --todo path/to/TODO.md
python3 <skill dir>/tools/todo_intake.py --drain
python3 <skill dir>/tools/todo_intake.py --drain --apply --judgments-json judgments.json
python3 <skill dir>/tools/todo_health.py
```
