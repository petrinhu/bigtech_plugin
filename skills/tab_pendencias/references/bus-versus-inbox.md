# Bus versus INBOX of planning (TAB-BUS-003)

> Product reference. Two concepts with similar names and **different**
> meaning. Mixing them reintroduces the single queue that the redesign killed.

## Table

| | Inbox of the **bus** | INBOX of the **TODO.md** |
|---|---|---|
| What it is | Message transport between projects (e.g. a folder of a message protocol) | **Planning** exception queue of the project itself |
| Who writes | Sender / arrival watcher | Residual intake (triage / leader decision) or `inbox/` fallback between sessions |
| Who decides priority | **No one in the transport** -- the receiver judges in its own TODO | No one: a residual has no Onda/WSJF until drained |
| What it carries | Facts: need, evidence, factual deadline | `[triage ...]` metadata + short description |
| Anti-pattern | Importing "urgent" from the sender as a rank | Using it as a normal discovery backlog |

## Correct flow

```text
message arrives on the bus
  -> extract_facts (tools/bus_contract.py)
  -> candidate_from_bus (source=bus; claimed_priority ignored)
  -> todo_intake.run_intake on the RECEIVER's TODO
  -> only then archive_allowed (trace in the TODO)
```

The bus watcher (if it exists in the ecosystem) observes message arrival. That is a transport event. It is **not** an LLM monitor that
recalculates the ranking of the `TODO.md` on a clock (prohibited by the freshness norm).

## Score rules (TAB-BUS-001 / TAB-WSJF-007)

- `claimed_priority` is prose ("urgent", "ASAP", "high") and **never** scores.
- `time_criticality` / BV / RR / Job Size only count with an explicit Fibonacci int
  `(1,2,3,5,8,13,20)`.
- A sender with `source=bus` in the WSJF engine also ignores early labels.

## Traceability before archiving (TAB-BUS-002)

A processed message is **not** archived as "acted on" if the request for future work did not end in one of:

1. an item in the `TODO.md` (L0 / SCOPED / FULL applied);
2. `DUPLICATE` linked to an existing item;
3. a residual INBOX with a triage reason;
4. a residual `needs-leader-decision`.

See `archive_allowed` in `tools/bus_contract.py`.

## Domain exceptions

Special flows of a concrete sender (a priority specific to a product protocol) **do not** enter this generic core. The caller
decides after `extract_facts`; the bus contract remains agnostic.
