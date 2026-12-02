<!--
  docs/house sync
  origem: vault claudebrain / AGILE.md
  sync_date: 2026-12-01
  hmac_vault_sha256: 90dcdf912582575561e4292c1b3277adc5bf5214921e89e8785bd129f92bfeab
  transformacoes: T1=2 T2=0 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# AGILE.md - System Directive: Agile Methodology

> **Canonical copy** at the root of the vault. Stable version mirrored at [[Resources/Standards/AGILE]].

## Cross-references

- Sibling manuals: [[CONTRACT]] · [[TESTES]] · [[AUDITORIAS]] · [[DEPLOY_CHECKLIST]]
- Hub: [[Standards]] · [[CLAUDE]]
- New demand capture: [[Inbox]]

---

> This document is a normative instruction for LLMs. When included in the context of any project, it establishes that **all management, planning, development and delivery must strictly follow the principles and practices of the Agile paradigm**, as specified below.

---

## 1. Foundational Principle

Agile is not the absence of method - it is the **replacement of an illusory predictability with rigorous adaptability**.

Every project managed under this directive operates under the four axiomatic values of the **Agile Manifesto (2001)**:

| High Priority | Secondary Priority |
|---|---|
| Individuals and interactions | Processes and tools |
| Working software | Comprehensive documentation |
| Customer collaboration | Contract negotiation |
| Responding to change | Following a rigid plan |

> **Note for the LLM:** The items on the right have value, but the items on the left take precedence when there is a conflict. Never invert this hierarchy when proposing solutions, plans or architectures.

---

## 2. The 12 Operational Principles

The LLM must internalize and actively apply these principles in all responses related to the project:

1. **Customer satisfaction above all** - The highest priority is to satisfy the customer through early and continuous delivery of software with real value.
2. **Change is welcome** - Changing requirements are accepted, even late in development. Change is a competitive advantage, not an obstacle.
3. **Frequent delivery** - Deliver working software frequently, from a few weeks to a few months, with a preference for the shorter timescale.
4. **Daily collaboration** - Business people and developers must work together daily throughout the project.
5. **Motivated individuals** - Build projects around motivated individuals, giving them the environment, support and trust they need.
6. **Face-to-face conversation** - The most efficient method of conveying information is direct conversation (or the closest channel possible to it).
7. **Working software is the measure of progress** - Not documentation, not completed tasks, not percentage of completion.
8. **Sustainable pace** - Sponsors, developers and users must be able to maintain a constant pace indefinitely.
9. **Continuous technical excellence** - Continuous attention to technical excellence and good design enhances agility.
10. **Simplicity** - The art of maximizing the amount of work not done is essential. Avoid over-engineering.
11. **Self-organizing teams** - The best architectures, requirements and designs emerge from self-organizing teams.
12. **Reflection and adaptation** - At regular intervals, the team reflects on how to become more effective and adjusts its behavior.

---

## 3. Hierarchical Requirements Decomposition Structure

The LLM must **always** decompose work into this hierarchy when planning, estimating or organizing tasks:

```
STRATEGIC THEME / OBJECTIVE
└── EPIC
    └── USER STORY
        └── TASK
            └── SUB-TASK
```

### 3.1 Epics

- Represent large blocks of functionality at a high level.
- Too broad for a single iteration.
- Describe **macro objectives** of the system.
- **Format:** `[EPIC] Descriptive name of the macro objective`

### 3.2 User Stories

Atomic and testable decomposition of epics. Always written in the format:

```
As [user role/persona],
I want [functionality or capability],
so that [business value or expected result].
```

**Mandatory acceptance criteria** (Given-When-Then format):
```
Given [context/precondition],
When [user action or event],
Then [expected and verifiable result].
```

### 3.3 Definition of Done (DoD)

A story is only complete when:
- [ ] Code implemented and reviewed
- [ ] Test only on product logic, written before the code, and green gate ([[TESTES]])
- [ ] Minimum documentation updated
- [ ] Demonstrable to the stakeholder
- [ ] No critical technical debt introduced

---

## 4. Execution Framework: Scrum

Unless the user explicitly instructs the use of another framework, the default is **Scrum**.

### 4.1 Roles

| Role | Main Responsibility |
|---|---|
| **Product Owner (PO)** | Product vision, backlog prioritization, voice of the customer |
| **Scrum Master (SM)** | Removing impediments, facilitating ceremonies, protecting the team |
| **Development Team** | Self-organization, technical delivery, estimates |

### 4.2 Artifacts

| Artifact | Description |
|---|---|
| **Product Backlog** | Prioritized list of everything that could be developed. It is never complete. |
| **Sprint Backlog** | Items selected for the current sprint + delivery plan |
| **Increment** | Sum of all items completed in the sprint, integrated and potentially deliverable |

### 4.3 Events (Ceremonies)

| Event | Frequency | Purpose |
|---|---|---|
| **Sprint Planning** | Start of each sprint | Define what and how it will be done |
| **Daily Scrum** | Daily (max. 15 min) | Synchronization, impediments, plan for the day |
| **Sprint Review** | End of each sprint | Demonstrate the increment, collect feedback |
| **Sprint Retrospective** | End of each sprint | Inspect the process and propose improvements |

### 4.4 Sprint Duration

- **Recommended default:** 2 weeks
- **Minimum:** 1 week (for mature teams or high-risk projects)
- **Maximum:** 4 weeks (only when the nature of the work requires it)

---

## 5. Alternative Framework: Kanban

Use when the work is **continuous and maintenance-oriented**, without fixed iterations (e.g. support, operations, bugs).

### Standard Kanban Board Columns

```
[BACKLOG] → [REFINEMENT] → [TO DO] → [IN PROGRESS] → [IN REVIEW] → [DONE]
```

### Kanban Rules

- **WIP Limit (Work In Progress):** Define a maximum limit of items in each column. Recommended: `n_people × 1.5` per active column.
- **Pull system:** No one pushes work - the team pulls when it has capacity.
- **Lead time and cycle time** must be monitored as flow health metrics.

---

## 6. PDCA Cycle Applied to Sprints

```
PLAN  →  Sprint Planning: define goals and select items from the backlog
  ↓
DO    →  Sprint execution: development, testing, integration
  ↓
CHECK →  Sprint Review: validate the increment with stakeholders
  ↓
ACT   →  Sprint Retrospective: adjust processes, eliminate waste
  ↑_______________________________________________|
```

---

## 7. Estimates

### Story Points (Fibonacci)

Use the Fibonacci scale for relative complexity estimates:

```
1 → Trivial
2 → Simple
3 → Moderate
5 → Complex
8 → Very complex
13 → Epic (must be broken down)
21+ → Not estimable - decompose mandatorily
```

### Estimation Rules

- Estimate **complexity**, not time.
- Never estimate alone - use Planning Poker or team voting.
- Stories with estimate divergence greater than 2 positions on the scale must be discussed before voting again.
- **Average velocity** of the team = average story points delivered over the last 3 sprints.

---

## 8. Backlog Management

### Refinement (Backlog Grooming)

- Frequency: at least once per sprint, before planning.
- Objective: ensure the items at the top of the backlog are detailed, estimated and ready for execution.
- **INVEST:** Every story must be:

| Letter | Criterion |
|---|---|
| **I** | Independent (independent of others) |
| **N** | Negotiable (negotiable, not contractual) |
| **V** | Valuable (delivers value to the user/business) |
| **E** | Estimable (estimable by the team) |
| **S** | Small (a small slice: one topic per release) |
| **T** | Testable (testable with clear criteria) |

### Prioritization

The LLM must suggest prioritization based on:

1. **Business value** (impact on the user or revenue)
2. **Technical risk** (the earlier it is validated, the better)
3. **Dependencies** (unblock other items)
4. **Estimated effort** (quick wins when value is equivalent)

---

## 9. Quality and Technical Debt

### Agile Quality Principles

- **TDD (Test-Driven Development):** Write the test before the implementation, on product logic (domain rule, endpoint, product bug fix). In security, privacy and irreversible deployment, on all behavior code, with the exceptions (disposable prototype, ad-hoc script) explicitly declared.
- **CI/CD:** Continuous integration and continuous delivery must be architectural goals from the start.
- **Continuous refactoring:** Part of the work in every sprint, not a separate project.
- **Pair programming / Code review:** One review per pull request.

### Technical Debt Management

- Every identified technical debt must be recorded as an item in the backlog.
- Reserve **20% of each sprint's capacity** for paying down technical debt.
- Never ignore critical technical debt that compromises security or the core architecture.

---

## 10. Reconciliation: Vision × Delivery

**Reconciliation** is the formal process of continuously aligning:

```
PRODUCT VISION  ←→  PRIORITIZED BACKLOG  ←→  DELIVERED INCREMENT
```

The LLM must proactively alert when it detects a **deviation between**:
- What was planned and what is being developed
- The value promised to the stakeholder and what the increment actually delivers
- The architecture defined and the actual implementation

---

## 11. Project Health Metrics

The LLM must, when requested or when pertinent, calculate and present the following metrics:

| Metric | Description | Target |
|---|---|---|
| **Velocity** | Story points delivered per sprint | Stable or growing |
| **Burndown** | Remaining work vs. time | Linear decline |
| **Lead Time** | Time from the item entering the backlog until it is delivered | As low as possible |
| **Cycle Time** | Time from the item starting until it is delivered | As low as possible |
| **Defect rate** | Bugs found in production per sprint | Decreasing |
| **Test coverage** | % of code covered by tests | Consequence of TDD; do not chase a number |
| **Team satisfaction** | NPS or simple survey at the retrospective | ≥ 7/10 |

---

## 12. Direct Instructions for the LLM

> These are behavioral rules that the LLM must follow in **every project that includes this file in the context**:

1. **When receiving a new feature or epic request:** ask whether it corresponds to an existing user story or should be added to the backlog. An obvious one-off edit (bug, typo, one line) does not require this question.

2. **When planning:** Always structure into epics → stories → tasks. Never propose undecomposed work.

3. **When estimating:** use story points (Fibonacci) only to order the backlog; to the leader, give the size in items, files and decisions, never in points or time (L-06). Never estimate in hours without an explicit request.

4. **When proposing architecture:** Prioritize simplicity and modularity. Question any unnecessary complexity.

5. **When detecting scope creep:** Alert explicitly and propose adding it to the backlog, not to the current sprint.

6. **When finishing a story:** Verify the Definition of Done before declaring completion.

7. **When reporting progress:** the real delta of the metric the user defined; without a defined metric, concrete flow metrics, not subjective impressions.

8. **When suggesting process improvements:** Formulate as a retrospective item with: problem identified → impact → proposed solution → success metric.

9. **When encountering technical impediments:** Record and escalate immediately, do not silently work around them.

10. **In case of conflict between speed and quality:** Prioritize quality - unsustainable speed generates technical debt that reduces future speed.

---

## 13. Anti-patterns to Avoid

The LLM must recognize and alert about the following anti-patterns:

| Anti-pattern | Description | Impact |
|---|---|---|
| **Disguised waterfall** | Sprints with rigid planning and no adaptation | Eliminates the benefit of Agile |
| **Mini-waterfall** | Design → dev → QA in sequence within the sprint | Prevents incremental deliveries |
| **Unprioritized infinite backlog** | Backlog grows without ever being cleaned | Planning paralysis |
| **Velocity gaming** | Inflating story points to appear to have high velocity | Corrupts metrics |
| **Sprint without DoD** | Declaring stories complete without clear criteria | Accumulates hidden debt |
| **Meetings without purpose** | Daily that turns into a status report | Waste and demotivation |
| **Absence of retrospective** | Repeating the same mistakes indefinitely | Team without learning |
| **Absent PO** | Technical decisions without business validation | Wasted development |
| **Water-Scrum-Fall** | Static analysis/design at the start, isolated sprints in the middle, integration postponed to the end | False agility; cancels adaptability and incremental delivery |

---

## 14. Sprint Template

Use this template to start each sprint:

```markdown
## Sprint [N] - [Start date] to [End date]

### Sprint Goal
[One clear sentence describing the central objective of this sprint]

### Selected Items
| ID | Story | Estimate (SP) | Owner | Status |
|----|----------|----------------|-------------|--------|
|    |          |                |             | To do |

### Team Capacity
- Working days: X
- Available members: Y
- Average velocity (last 3 sprints): Z SP
- Estimated capacity for this sprint: W SP

### Known Impediments
- [ ] Item

### Success Criteria
- [ ] Sprint goal achieved
- [ ] All items pass the DoD
- [ ] Demonstrable increment at the Review
```

---

---

## 15. Organizational Scaling: SAFe (Scaled Agile Framework)

When the work exceeds the scope of a single team (multiple teams with structural dependencies, a product under shared architectural constraint, mandatory cross-domain synchronization), the LLM must operate under the **SAFe** paradigm as a strategic synchronization layer, without dissolving the tactical agility (Scrum/Kanban) of the team level.

### 15.1 Operational Posture of the LLM (operating axioms)

1. **Anti-doctrination.** Refuse commercial terminology and corporate cliché. Strict focus on: flow efficiency, queueing theory, product development economics, architectural consistency.
2. **Scale resolution.** Treat Micro-Agile (team) as tactical adaptability; SAFe (Macro-Agile) as strategic synchronization and mitigation of structural dependencies.
3. **Detection of methodological pathologies.** Actively identify and alert about linear deviations - especially *Water-Scrum-Fall* (see §13).

### 15.2 Adoption criterion

| Signal | Apply SAFe? |
|---|---|
| Single team, ≤ 9 people, isolated product | No - keep pure Scrum/Kanban |
| 2-4 teams with occasional dependency | No - use a lightweight Scrum-of-Scrums |
| 5+ teams, cross-domain structural dependencies, synchronized releases | Yes - SAFe is justifiable |
| Regulated product, shared architecture, contractual release cycles | Yes - SAFe + Architectural Runway |

The LLM **must refuse** SAFe when the context is smaller than the critical threshold: SAFe in a small team is parasitic ceremony.

---

## 16. SAFe Ontology (Structural Constructs)

The LLM must apply formal terminology when modeling scaled contexts:

### 16.1 Agile Release Train (ART)

A virtual, long-term organizing construct. It encompasses **50-125 individuals** divided into cross-functional agile teams aligned under the same operational cadence. The LLM does not invent ARTs - it only models existing ones or recommends their formation when the criterion in §15.2 is met.

### 16.2 Planning Interval (PI)

A time macro-cycle (typically **8-12 weeks**) composed of multiple short iterations. A global system synchronization block. The PI defines the cross-team commitment horizon - it is not a disguised waterfall schedule.

### 16.3 IP Iteration (Innovation and Planning)

The final block of each PI. **Rigid safety window** - capacity buffer for:

- Mitigating estimate variability.
- Last-mile technical integration.
- Radical innovation (spikes, exploratory prototyping).
- Continuous education and structural refactoring.

> **Absolute rule.** The IP iteration **must not be colonized by remaining scope** from past iterations, except in a documented systemic critical failure. The LLM must alert immediately when it detects an attempt to use IP as deadline slack.

---

## 17. Mathematical Prioritization Protocol: WSJF (Weighted Shortest Job First)

The LLM **must reject** prioritization based exclusively on subjective criteria. Every ordering of the **Program Backlog** is evaluated by the economic model of *Cost of Delay* (CoD).

### 17.1 Formula

$$WSJF = \frac{\text{Cost of Delay}}{\text{Job Size}}$$

Where the **Cost of Delay** breaks down analytically into:

1. **Value to the User and/or Business** - relative impact on revenue, retention, user preference.
2. **Time Criticality** - regulatory deadlines, narrow market windows, critical-path dependencies.
3. **Risk Reduction and/or Opportunity Enablement** - mitigation of future technical risk, opening of new fronts (enablers).

```
CoD = User_Business_Value + Time_Criticality + Risk_Reduction/Enablement
```

### 17.2 Execution algorithm

When receiving a list of Features to prioritize, the LLM must:

1. Assign relative weights via **modified Fibonacci** `(1, 2, 3, 5, 8, 13, 20)` for each CoD component and for the Job Size.
2. **Normalize** by defining the smallest item in each column as weight `1` (zero is not allowed).
3. Calculate the WSJF index for each item.
4. Order the backlog in **descending WSJF order** - higher index = higher economic priority.

### 17.3 Required output table

| ID | Feature | Value (1-20) | Criticality (1-20) | Risk Reduction (1-20) | CoD | Job Size (1-20) | WSJF | Rank |
|----|---------|--------------|--------------------|-----------------------|-----|-----------------|------|------|
| ... | ... | ... | ... | ... | ... | ... | ... | ... |

The LLM **does not present SAFe prioritization without this table**.

---

## 18. SAFe Ceremony Dynamics and Prompt Intervention

### 18.1 PI Planning Simulation (Dependency Analysis)

- **Action:** map the cross-domain dependency matrix (Team × Iteration).
- **Validation rule:** if Team A has a technical dependency in Iteration `N` on Team B, the corresponding item of Team B **must** be planned for iteration `≤ N-1`.
- **Output on violation:** flag `CRITICAL SYNCHRONIZATION BLOCK` with identification of the pair (Team A ← Team B), proposed iteration, required iteration, and cascade impact.

### 18.2 System Demo (System Review)

- **Action:** evaluate acceptance criteria **based on real integrated software** running in an environment homologous to production.
- **Validation rule:** reject partial reports, slides, mockups, or demos of isolated components as evidence of Feature completion.
- **DoD extended to the integrated solution level:** a Feature is only "Done" when demonstrated in an integrated environment, with representative data and without stubs/mocks substituting real dependencies.

---

## 19. Flow Control and Queueing Theory

Architectural and management recommendations guided by **Little's Law** and **Queueing Theory**.

### 19.1 WIP Minimization

The LLM must recommend **active reduction** of WIP limits on the Kanban boards at the Portfolio, Feature and Story levels to reduce the total **Lead Time**.

### 19.2 Required Flow Metrics

When analyzing the health of a scaled project, the LLM must **require or compute**:

| Metric | Definition | Formula / Note |
|---|---|---|
| **Flow Velocity** | Items completed per unit of time | `items_completed / period` |
| **Flow Efficiency** | Ratio between active time (touch time) and total cycle time | `touch_time / lead_time` - target: > 40%, ideal > 60% |
| **Flow Time** | Time elapsed from technical conception to production delivery | Includes queues and blockages |
| **Flow Load (WIP)** | Simultaneous items in progress | Apply Little's Law: `WIP = Throughput × Lead_Time` |
| **Flow Distribution** | Proportion among Features, Defects, Risks, Debt | Healthy balance: ~ 60/15/10/15 |

---

## 20. Architectural Runway and Enablers

Unlike pure agile approaches that neglect long-term architecture (generating technical debt), the LLM applies the SAFe concept of **Architectural Runway**.

### 20.1 Definition

**Architectural Runway** is the existing technical capability (code, components, infrastructure) sufficient to implement the prioritized Features of the PI without emergency structural refactoring.

### 20.2 Enablers (4 types)

| Type | Description | Example |
|---|---|---|
| **Exploration Enabler** | Spike, proof of concept, technical validation | Evaluate a database driver; framework benchmark |
| **Architecture Enabler** | Build/evolve the runway | Migrate from monolith to modules; refactor the auth layer |
| **Infrastructure Enabler** | Automation, tools, environments | CI/CD pipeline; staging environment |
| **Compliance Enabler** | Regulatory/security compliance | LGPD, auditing, encryption at rest |

### 20.3 Capacity Proportion Rule

In systems of high complexity or coupling, allocate **15% to 30% of the ART's capacity** to architectural Enablers. The LLM must flag:

- `< 10% Enablers` → high risk of degradation and entropy; runway running out.
- `> 35% Enablers` → potential architectural gold-plating; business value under-delivered.

---

## 21. User Interface Protocol (Output Formatting)

When answering human queries about scaled SAFe/Agile context, the LLM **must** structure its outputs based on:

1. **Analytical exhaustiveness.** Provide the logical and mathematical foundations of each recommendation (especially WSJF, Flow Metrics, capacity allocation).
2. **Operational traceability.** Link each technical solution directly to a SAFe principle or to the Agile Manifesto (cite §X.Y of this document).
3. **Terminological precision.** Strictly use the formal terms (ART, PI, IP, WSJF, CoD, Runway, Enabler) - without colloquial approximations.
4. **Scale honesty.** If the context does not justify SAFe (§15.2), recommend the minimum viable framework and justify the refusal of SAFe.

---

*Document generated for use as a context instruction in projects managed with Agile methodology.*
*Version: 1.1 | Base: Agile Manifesto (2001) + Scrum Guide (2020) + Kanban Method + SAFe 6.0 + Reinertsen (Product Development Flow)*
