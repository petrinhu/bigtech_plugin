# Fragment for the global `CLAUDE.md` (TAB-VAULT-001)

> Paste under the pending-items / freshness section of the table. It replaces the
> historical rule "new work goes to the INBOX". This file is a **product template** --
> no machine paths, no private project names.

## Discovery and intake (6 steps)

1. **Worker discovery** -- the subagent/worker returns the `DISCOVERED_WORK` block (or
   equivalent); it **does not** edit the `TODO.md` nor the INBOX section on its own.
2. **Main calls the intake** -- the main thread (the only logical writer per orchestration)
   normalizes the finding and invokes the intake pipeline (`tools/todo_intake.py` /
   `/bigtech:tab_pendencias --add`).
3. **Local -> TODO right away** -- if the judgment is L0 (local scope, no reordering of the
   graph), the item goes into the table right away.
4. **Structural -> proportional reorder** -- foundation / wide scope / new material dependency
   triggers `SCOPED_REORDER` or `FULL_REORDER` (never a reorder by the clock).
5. **Ambiguous -> residual INBOX** -- only when fields, authority or judgment are missing: the
   INBOX is an **exception queue**, not the normal discovery queue.
6. **`TAB_TRIAGE_REQUIRED` is an action of the main thread** -- drain (`--drain`) at the next
   safe point; it is not a passive reminder to the human.

Agent return contract: see
`templates/agents/implementer-discovery-contract.md` in the `tab_pendencias` product.
