# Discovery contract for implementer agents (TAB-VAULT-003)

> Product template. Implementation agents **do not** record in the INBOX
> nor edit the `TODO.md` ranking. They return findings to the main thread.

## Rules

1. **Do not edit** the `TODO.md`, the INBOX section, nor `inbox/` on your own.
2. **Do not** assign priority, Wave or WSJF to the finding.
3. **Cite** the source item (`source_item`) when the discovery came from an item in progress.
4. Return the structured block below in the final return (in addition to the work report).
5. Priority and route (L0 / SCOPED / FULL / residual) belong to the
   **main + skill** (`intake_agent_bridge` + `todo_intake`).

## Mandatory block

```text
DISCOVERED_WORK
source_item: <current ID or unknown>
description: <discovered work, 1 line>
evidence: <file:line / test / log>
known_dependencies: <IDs separated by commas, or unknown>
blast_radius: <local|component|system|unknown>
```

### Fields

| Field | Mandatory | Notes |
|---|---|---|
| `source_item` | yes | ID of the item the agent was executing, or `unknown` |
| `description` | yes | Fact, not rhetorical priority ("urgent") |
| `evidence` | yes | A reproducible clue |
| `known_dependencies` | yes | Existing IDs or `unknown` |
| `blast_radius` | yes | Heuristic for the bridge: local->L0, component->SCOPED, system->FULL, unknown->triage |

## Multiple findings

Repeat the block once per discovery. Do not aggregate into free prose without the
`DISCOVERED_WORK` marker.

## What the main does

1. `parse_discovered_work` + `judgment_from_discovered` (no LLM in the core).
2. `todo_intake.run_intake(..., apply=True)` under lock.
3. If residual / leader decision: present 2-3 options to the leader when that is the
   case; call the intake again after the decision.

## Out of scope for this contract

- Cosimo decides the orchestration complexity; Cosmo coordinates execution when
  needed -- unchanged.
- Sessions without a common orchestrator use `concurrent_inbox.write_discovery`
  (fallback between sessions), not this block.
