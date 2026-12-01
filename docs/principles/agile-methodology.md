# Mandatory agile methodology
> The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.


**Scope**: this document applies to **every project that uses the bigtech constellation**, without the need for a local copy. It defines the Agile paradigm (Manifesto 2001 + Scrum Guide 2020 + Kanban) **and its scaling via SAFe 6.0** as a contract for management, planning and delivery.

Related principles: [architecture and principles](arquitetura-principios.md) · [anti-patterns](anti-patterns.md). The [AGILE](../house/AGILE.md) manual details the rituals and artifacts; WSJF prioritization is operated by the skill `/bigtech:tab_pendencias`.

Content covered by the directive:

**Micro-Agile (team, §1-14):**

- The 4 values of the Manifesto and 12 operating principles (prioritize individuals, working software, collaboration, responding to change).
- Mandatory decomposition into Theme, Epic, User Story, Task, Subtask.
- Stories in the format "As X, I want Y, so that Z" + Given-When-Then acceptance criteria.
- Definition of Done (DoD): code reviewed, tests passing, minimal docs updated, demonstrable, no new critical debt.
- Scrum as the default framework (fixed-length sprints, defined by the project; ceremonies: Planning, Daily, Review, Retrospective). Kanban when the work is continuous (support, ops, bugs).
- Estimates in story points (Fibonacci 1, 2, 3, 5, 8, 13, 21+).
- INVEST for refinement, PDCA per sprint, technical debt reserving 20% of capacity.
- Anti-patterns: disguised waterfall, mini-waterfall, unprioritized backlog, velocity gaming, sprint without DoD, absence of retrospective, **Water-Scrum-Fall**.
- 10 direct behavioral instructions (ask whether it fits an existing story, plan epic-story-task, estimate in SP, flag scope creep, escalate impediments, prioritize quality over velocity).

**Macro-Agile / SAFe (§15-21, activated under a scale criterion):**

- **LLM stance:** anti-indoctrination (refuse corporate cliché), scale resolution (Micro vs Macro), pathology detection (Water-Scrum-Fall).
- **SAFe ontology:** Agile Release Train (ART, 50-125 people), Planning Interval (PI, fixed planning period defined by the project), IP Iteration (rigid buffer - **do not colonize it with remaining scope**).
- **WSJF (Weighted Shortest Job First):** `WSJF = CoD / Job Size` where `CoD = Value + Time Criticality + Risk Reduction/Enablement`. Weights via modified Fibonacci `(1,2,3,5,8,13,20)`. An output table is mandatory when prioritizing the Program Backlog.
- **SAFe rituals:** PI Planning with a cross-team dependency matrix (critical block if Team A depends on Team B in the same iteration); System Demo accepts only real integrated software in a staging environment.
- **Flow Metrics (Little's Law, Reinertsen):** Flow Velocity, Flow Efficiency (touch_time/lead_time, target >40%), Flow Time, Flow Load (WIP), Flow Distribution. Actively minimize WIP.
- **Architectural Runway + Enablers:** allocate 15-30% of the ART's capacity to Enablers (Exploration / Architecture / Infrastructure / Compliance). Raise an alert if `<10%` or `>35%`.
- **SAFe adoption criterion:** a single team or ≤4 teams with occasional dependency → refuse SAFe (parasitic ceremony). 5+ teams with structural dependencies or a regulated product → SAFe is justifiable.
- **SAFe-aware output formatting:** analytical exhaustiveness, operational traceability (cite §X.Y), formal terminological precision, honesty about scale.

## Universal adaptations (precedence over the base paradigm in case of conflict)

1. **Surgical requests**: the question "does this request fit an existing story?" does not apply to obvious one-off edits (bug fix, typo, one-line adjustment). Only a **new feature or epic** request requires the question, confirmation, or explicit addition to the backlog.
2. **TDD over coverage**: no numeric coverage target applies here. TDD (red, green, refactor; see [architecture and principles](arquitetura-principios.md)) is mandatory for behavioral code; coverage is a consequence of TDD, not a goal. Do not inflate tests just to hit a number.
3. **Tabular `TODO.md` as the backlog**: the project backlog lives in the `TODO.md` at the root (format of the skill `/bigtech:tab_pendencias`). Mapping: column `Grupo` corresponds to Epic, each row is a Story or Task, and `Dificuldade` (column values Baixa, Média, Alta) maps to story points: Baixa = 1-2, Média = 3-5, Alta = 8. Do not create a parallel `BACKLOG.md`. New items follow the User Story format in the description when applicable; legacy items do not need to be rewritten.
4. **Solo team**: in a project with a single developer, team ceremonies (Daily, Planning, Review, Retro) become implicit self-review/self-retro via commits/changelog/`TODO.md`. Roles (PO, SM, Dev) are accumulated by the same person, but each decision must be taken with the mindset of the corresponding role.
5. **Extended Definition of Done** for projects with hooks/CI: in addition to the 5 items of the base paradigm, add "automated smoke test green" and "pre-commit/pre-push clean".
6. **Conventional Commits are an implicit DoD**: a commit `feat:`/`fix:`/`refactor:` etc. is the minimum evidence that the story is ready for Review. Stories without a commit do not pass the DoD.

## See also

- Rituals, artifacts and operational detail: [AGILE](../house/AGILE.md).
- Architecture, SOLID, DRY and TDD: [architecture and principles](arquitetura-principios.md).
- Universal anti-patterns to avoid: [anti-patterns](anti-patterns.md).
