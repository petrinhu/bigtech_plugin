# Aggregator hub (TAB-HUB-001)

> Product reference. The hub is a **derived view, read-only**. It is not a backlog, not an INBOX, and it does not receive `--add` / `--drain`.

## What it is

A `TODO.md` (or panel) that **aggregates counts** from several project `TODO.md` files. The source of truth remains each project.

```text
request / discovery
  -> source project TODO (intake)
  -> hub regeneration (external script, if one exists)
  -> updated view
```

## What it is NOT

- An editable work queue.
- A destination for `DISCOVERED_WORK` or for a bus message.
- A place for a `## INBOX (descobertas não priorizadas)` section (which, in a project `TODO.md`, comes BEFORE the table -- see `frescor-da-tabela.md` SS5).
- A replacement for a project's `TODO.md`.

## Mechanical protection in the product

If the `TODO.md` directory has a `.tab_pendencias.ini` file with:

```ini
[hub]
derived = true
```

then `todo_intake.run_intake` and `todo_intake.run_drain` under **`--apply`** refuse the write with the error `hub_is_derived_readonly`. Dry-run can still classify (diagnostics), but it does not write.

Function: `todo_intake.is_derived_hub(todo_path)`.

## Generator

This product does **not** embed a hub generator (anti-OE, that is, anti over-engineering). If the ecosystem has a deterministic script, it runs **after** the change in the project TODO, or it marks the view as stale in an objective way.

Backlog item of the product itself: `TAB-HUB-GEN` (generator, if it is ever needed). Until then, the hub is documentation plus a write guard.

## How to mark a hub

1. Create the view file (it can be Markdown with counts).
2. Place `.tab_pendencias.ini` next to it with `[hub] derived = true`.
3. Do not attach an INBOX. Do not run intake with `--apply` there.
