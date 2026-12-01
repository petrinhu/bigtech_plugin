# House overlay: freshness of the pending-items table (TAB-VAULT-002)

> **Vault** document (overlay). It explains the rationale of the house and the integration
> with agents/bus. The **generic, project-agnostic norm** lives in the product:
>
> `skills/tab_pendencias/references/frescor-da-tabela.md`
>
> Do not duplicate the parser, CLI, column schema or check catalog here.
> When the product norm and the house policy diverge in mechanical detail, the product wins;
> this overlay only adds thresholds and integrations.

## What this overlay covers

1. **Rationale** -- why the house separates syncing (cheap) from reordering (expensive) and
   why the INBOX stopped being the normal discovery queue.
2. **Bridge to the skill** -- relative path in the memory clone:
   `skills/tab_pendencias/` (submodule of the published product).
3. **House thresholds** (opt-in via `.tab_pendencias.ini` in the project):
   - `[signals] triage_max_cycles` / `triage_max_age_days` (product defaults if absent);
   - profile `casa` in `[profile] name = casa` only when the project adopts the extra
     conventions (CHK-12..14).
4. **Agents** -- implementers return `DISCOVERED_WORK`; main + skill judge and persist.
   See `skills/tab_pendencias/templates/agents/implementer-discovery-contract.md`.
5. **Bus** -- transport of facts between projects; the sender's rhetorical priority does
   **not** score. See `skills/tab_pendencias/references/bus-versus-inbox.md`.
6. **Aggregating hub** -- read-only derived view; never an editable queue. See
   `skills/tab_pendencias/references/hub-agregador.md`.

## What does NOT stay in this overlay

- Status vocabulary, DoD for transitions, the ID-in-commit rule -- in the product reference.
- Intake cascade, journal, lock, WSJF -- in the product's `SKILL.md` / `tools/`.
- Absolute machine paths of the author or secrets.

## Discovery pipeline (summary)

```text
worker discovers
  -> DISCOVERED_WORK (without editing the TODO)
  -> main + intake
  -> L0 / SCOPED / FULL / residual INBOX / DUPLICATE
```

The residual INBOX is an exception queue. `TAB_TRIAGE_REQUIRED` is a duty of the main thread at
SessionStart/health, not a cosmetic reminder.
