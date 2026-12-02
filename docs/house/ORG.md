<!--
  docs/house sync
  origem: vault claudebrain / ORG.md
  sync_date: 2026-12-01
  hmac_vault_sha256: 2a0e860605fa4314150ac8c9add0a0cf596e00b76b373a9872c5746a353bca46
  transformacoes: T1=0 T2=1 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# ORG.md — Bigtech-style Organization for Claude

> Governance manual for the constellation of C-level agents and for pipeline routing. It combines the accumulated learning (agents, skills, hooks, manuals) with the artifacts `[[pipeline_release_1.0]]` and `[[lideranca_pipeline_release]]`. It structures `~/.claude` as a digital product company, scalable from the small project (early) to the bigtech.

Reference hub: [[Standards]]. Manuals: [[CONTRACT]], [[TESTES]], [[AGILE]], [[DEPLOY_CHECKLIST]], [[AUDITORIAS]], [[TOOLING]].

---

## 0. Supreme Authority (above the whole constellation)

Whoever operates this plugin is the supreme and sovereign leader of this organization.

The C-level constellation (Celso/CEO included) decides and writes the work order, but **the final word belongs to the user**. Decisions of the highest value (macro architecture, scope, stack, go/no-go, irreversible deploy, spending, any choice that is hard to reverse, and every medical/clinical decision) are ALWAYS his. He leads the teams when there is doubt or more than one option.

Operational rule: when there is doubt or more than one viable option, **ask via AskUserQuestion** (recommended option first), never decide alone. The user's pending items go together in a single AskUserQuestion, with up to 4 questions and multiSelect, never as a loose text list. When he says "resolve with clevel", the C-level decides, and the decision is marked "to be ratified". Executing what the user has already asked does not require a new question; any new choice follows the user's decision rules. Details in [[user-lider-supremo]] (global memory) and in the "Regra de design 2026-05-27" of the global CLAUDE.md.

---

## 1. Vision

The release pipeline (12 phases) crosses three domains: what to build, how to build it, and how to sell it. Each domain has a C-level. To run this in Claude, each C-level becomes a **planning agent**: it only decides and writes the work order, the highest-value decisions stay with the user, and the main thread is who dispatches the agents; the **operational agents** (already existing) execute. Consultation stays in the session, without an agent; any code change always goes to a specialist agent. Close the work order: files, behavior, the test that proves it (when there is product logic), the done criterion, and the prohibitions. Paste into it only the part of the law that matters, never the whole file, because the whole file spends the agent's context. Ask for a report of at most 6 lines, with the detail in a file. Each project's decisions live in a single file, append-only. A **Chief of Staff** (Cósimo) classifies the project's size and activates only what is needed, preventing over-engineering.

Anti-OE principle: **the process adapts to the size, never the other way around.** Cósimo (Chief of Staff) is the one who classifies the size and recommends the pipeline variant; the user confirms. See section 5.

---

## 2. The C-level constellation (proper name + role)

Naming: the name embeds the role's acronym, in order. Invocation as an agent by the slug `name-role`.

| Agent | Role | Acronym in the name | Domain | Phases | Delegates to (operational) |
|---|---|---|---|---|---|
| **Celso** | CEO | **C**els**O** | Strategy, arbitration | 0, 11 (coord.) | the other C-levels |
| **Capitolino** | CPO | **C**a**P**itolin**O** | Product, design | 0-3, 12 | product-manager, ux-researcher, business-analyst, ux-ui-designer, visual-design-director, ux-writer, accessibility-specialist, art-director, technical-writer |
| **Caetano** | CTO | **C**ae**T**an**O** | Product engineering | 4-9 | software-architect, tech-lead, frontend-engineer, backend-engineer, mobile-engineer, devops-sre, network-engineer, qa-engineer, performance-engineer, data-engineer, ml-engineer, applied-ai-engineer (with Caio), security-engineer (with Narciso) |
| **Camilo** | CMO | **C**a**M**il**O** | Marketing, GTM | 10, part of 11 | product-marketing-manager, growth-engineer, content-seo, pr-comms, community-manager |
| **Cosmo** | COO | **C**Osm**O** | Cross-functional execution | 6-11 | scrum-master, engineering-manager, customer-success, support-engineer, release-manager |
| **Narciso** | CISO | nar**CISO** | Security | 8 (and by design in 4) | security-engineer, network-security-engineer, compliance-legal |
| **Cândido** | CDO | **C**an**D**id**O** | Data, analytics, ML | 2 (instr.), 6-12 | data-engineer, data-scientist, ml-engineer |
| **Caio** | CAIO | **CAIO** (name = acronym) | AI as a capability (model, governance, responsible AI, agent fleet) | 2, 4, 6-8, 12 (when AI is a capability) | applied-ai-engineer, ml-engineer, data-scientist (with Cândido), security-engineer (with Narciso), compliance-legal (with Cláudio) |
| **Confúcio** | CFO | **C**on**F**úci**O** | Finance, budget | cross-cutting, 10 | no operational financial agent (hands-on analysis); infra cost with devops-sre, aligned with Caetano |
| **Cícero** | CRO | **C**íce**RO** | Revenue, sales | 10-11 | revenue-ops, customer-success (with Cosmo) |
| **Cláudio** | CLO | **CL**audi**O** | Legal, General Counsel | 8 | compliance-legal (with Narciso), internal-auditor (with Narciso and Caetano) |
| **Cósimo** | Chief of Staff | **C**ó**S**im**O** | Pipeline routing, anti-OE | all (meta) | classifies size and recommends which agents to activate; the user decides |

The CHRO is mapped for now to `engineering-manager` + `engineering-coach` (people). Promote to C-level only if the organization grows (recommendation of Cósimo; decision of the user). See pending item ORG-08.

### 2.1 Support agents by domain and by skill

The 71 plugin agents, counted on 2026-11-20, are divided into 12 C-levels (with Cósimo), 37 operational agents linked to a C-level (Delegates column above) and 22 support agents, which enter by domain or by skill and do not go through a C-level. The `product-marketing-manager` sits on Camilo's (CMO) line.

Invocation by the slug `name-role`. The 12 C-levels are `celso-ceo`, `capitolino-cpo`, `caetano-cto`, `camilo-cmo`, `cosmo-coo`, `narciso-ciso`, `candido-cdo`, `caio-caio`, `confucio-cfo`, `cicero-cro`, `claudio-clo` and `cosimo-chief-of-staff`.

| Domain | Agents | Entry |
|---|---|---|
| Game: design | lead-game-designer, level-designer, economy-designer, narrative-designer | skill proj_jogo |
| Game: production | game-producer | skill proj_jogo |
| Game: art, audio and code | 3d-artist-rigger, game-animator, audio-designer-composer, gameplay-engineer, engine-graphics-programmer | skill proj_jogo |
| Narrative | narrative-writer | no skill of its own; the narrative architecture belongs to the narrative-designer |
| Text review | revisor-textual | no skill of its own; read-only (in apply-fixes, returns the diff) |
| Medical expertise | dr-medico-perito, dr-medico-trabalho, dr-medico-psiquiatra | skill pericia-medica or each one's shortcut; mixed case goes through the skill, which triggers the quartet |
| Forensic legal | dr-advogado | shortcut dr-advogado; software compliance stays with claudio-clo |
| Teaching | learning-designer | shortcut learning-designer |
| Linux diagnostics | linux-diag | skill suporte-linux; read-only, the fix belongs to whoever called it |
| People development | engineering-coach | skill proj_software; promotion and formal evaluation stay with engineering-manager |
| Hardware and firmware | embedded-firmware-engineer, hardware-engineer | skill proj_software and proj_jogo, when there is hardware |
| Internationalization | i18n-l10n-specialist | skill proj_software and proj_jogo, when there is more than one language |

---

## 3. Org chart

```mermaid
graph TD
    CEO["Celso (CEO)\nstrategy + arbitration"]
    CoS["Cósimo (Chief of Staff)\nroutes pipeline, anti-OE"]
    CPO["Capitolino (CPO)"]
    CTO["Caetano (CTO)"]
    CMO["Camilo (CMO)"]
    COO["Cosmo (COO)"]
    CISO["Narciso (CISO)"]
    CDO["Cândido (CDO)"]
    CAIO["Caio (CAIO)"]
    CFO["Confúcio (CFO)"]
    CRO["Cícero (CRO)"]
    CLO["Cláudio (CLO)"]

    CEO --- CoS
    CEO --> CPO & CTO & CMO & COO
    CTO --> CISO & CDO & CAIO
    CMO --> CRO
    CEO --> CFO & CLO

    CPO -.delegates.-> product-manager & ux-researcher & business-analyst & ux-ui-designer & visual-design-director & ux-writer & accessibility-specialist & art-director & technical-writer
    CTO -.delegates.-> software-architect & tech-lead & frontend-engineer & backend-engineer & mobile-engineer & devops-sre & network-engineer & qa-engineer & performance-engineer & data-engineer & ml-engineer & applied-ai-engineer & security-engineer
    CMO -.delegates.-> product-marketing-manager & growth-engineer & content-seo & pr-comms & community-manager
    COO -.delegates.-> scrum-master & engineering-manager & customer-success & support-engineer & release-manager
    CISO -.delegates.-> security-engineer & network-security-engineer & compliance-legal
    CDO -.delegates.-> data-engineer & data-scientist & ml-engineer
    CAIO -.delegates.-> applied-ai-engineer & ml-engineer & data-scientist & security-engineer & compliance-legal
    CRO -.delegates.-> revenue-ops & customer-success
    CLO -.delegates.-> compliance-legal & internal-auditor
```

**Textual alternative to the org chart** (equivalent to the diagram above, for screen readers and for anyone who does not render Mermaid): at the top is **Celso (CEO)**, with **Cósimo (Chief of Staff)** beside him as the routing pair. The CEO directly oversees **Capitolino (CPO)**, **Caetano (CTO)**, **Camilo (CMO)** and **Cosmo (COO)**, and also **Confúcio (CFO)** and **Cláudio (CLO)**. **Caetano (CTO)** oversees **Narciso (CISO)**, **Cândido (CDO)** and **Caio (CAIO)**. **Camilo (CMO)** oversees **Cícero (CRO)**.

The delegation to operational agents is this: the CPO delegates to product-manager, ux-researcher, business-analyst, ux-ui-designer, visual-design-director, ux-writer, accessibility-specialist, art-director and technical-writer; the CTO delegates to software-architect, tech-lead, frontend-engineer, backend-engineer and mobile-engineer, devops-sre, network-engineer, qa-engineer, performance-engineer, data-engineer, ml-engineer, applied-ai-engineer and security-engineer (with Narciso); the CMO delegates to product-marketing-manager, growth-engineer, content-seo, pr-comms and community-manager; the COO delegates to scrum-master, engineering-manager, customer-success, support-engineer and release-manager; the CISO delegates to security-engineer, network-security-engineer and compliance-legal; the CDO delegates to data-engineer, data-scientist and ml-engineer; the CAIO delegates to applied-ai-engineer, ml-engineer, data-scientist, security-engineer and compliance-legal; the CRO delegates to revenue-ops and customer-success; the CLO delegates to compliance-legal and internal-auditor. The CFO has no operational agent of its own.

---

## 4. RACI, phase x C-level

R = Responsible (makes it happen), A = Approver (recommends the approval and answers for it; the final decision of high value belongs to the user, see section 0), C = Consulted, I = Informed.

| Phase | Celso CEO | Capitolino CPO | Caetano CTO | Camilo CMO | Cosmo COO | Narciso CISO | Cláudio CLO |
|---|---|---|---|---|---|---|---|
| 0. Ideation | A/R | C | I | I | I | - | - |
| 1. Discovery | A | R | C | C | I | - | - |
| 2. Definition | A | R | C | I | I | I | I |
| 3. Design | I | A/R | C | C | I | - | - |
| 4. Architecture | I | C | A/R | - | I | C | I |
| 5. Eng Setup | I | - | A/R | - | C | C | - |
| 6. Development | I | C | A/R | I | R | I | - |
| 7. QA | I | C | A/R | - | C | C | - |
| 8. Security/Compliance | A | I | C | I | I | A/R | A/R |
| 9. Beta | A | R | R | C | R | C | I |
| 10. GTM | A | C | I | A/R | R | I | C |
| 11. Release 1.0 | A/R | C | R | R | R | C | I |
| 12. Post | A | A/R | C | C | R | I | I |

Cândido (CDO), Caio (CAIO), Confúcio (CFO) and Cícero (CRO) join depending on the product: data as an asset, AI as a capability, business model, B2B revenue. Cósimo recommends when; the user decides. CDO↔CAIO boundary: the CDO governs the **data** (pipeline, quality, privacy, analytics); the CAIO governs the **model and the use of AI** (strategy, governance, responsible AI, agent fleet).

---

## 5. Pipeline variants by size (anti over-engineering)

Who classifies, re-evaluates and recommends: **Cósimo (Chief of Staff)**; the user decides. Criteria in `[[lideranca_pipeline_release]]` section 5 and in the agent itself.

| Variant | Size | Active C-levels | Ceremony | Phases |
|---|---|---|---|---|
| **Pipeline-Early** | early (minimalist or small project) | Celso, Caetano | none | collapsed |
| **Pipeline-Lean** | early (early-stage, 2-20 people) | + Capitolino, Camilo (light), Narciso (if sensitive data) | Kanban / Shape Up | light |
| **Pipeline-Padrão** | scale (50-500 people) | + Cosmo; core constellation | formal Scrum/Kanban | 12 complete |
| **Pipeline-Completo** | bigtech (500+ people) | + Cândido, Caio (if AI is a capability), Confúcio, Cícero, Cláudio | formal multi-team | branched by product |

> **NEVER classify as solo:** the constellation covers the roles; the human headcount (1) does not lower the size. Floor = early. The deprecated alias `solo` normalizes to `early`, with a warning. Headcount or human capacity is an auxiliary note and does not define the size. Size by complexity/criticality/scale (anti-OE by real need, not by scarcity of people).

Criticality rule: a small but critical project (health, money, PII) moves up a band in security (Narciso) and legal (Cláudio) at any size. AI rule: **AI as a central capability** (the product is AI or depends on it as its differentiator) activates Caio (CAIO) + `applied-ai-engineer` at any size; a one-off Claude integration does NOT wake the CAIO (it only uses the `claude-api` skill + `applied-ai-engineer`). Cósimo re-evaluates at each milestone and records the transitions in the [[Journal]]/eventos.

---

## 6. Pending-items table (canonical)

Status: ✅ Done · 🔄 In progress · 🟡 Partial · ⏳ Pending · 💡 Decision made · 🎨 Pending design · 🔍 Pending verification.

🟡 Partial is a status in the Status column of this table. The rule "partially is not done" applies to reporting the fulfillment of an order, not to that column.

| ID | Group | Technical Description | Priority | Prerequisite | Difficulty | Status | Audited State |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ORG-01 | AGENTS-C | Create 11 C-level agents + Chief of Staff in `~/.claude/agents/` (celso-ceo, capitolino-cpo, caetano-cto, camilo-cmo, cosmo-coo, narciso-ciso, candido-cdo, confucio-cfo, cicero-cro, claudio-clo, cosimo-chief-of-staff) | High | — | Medium | ✅ Done | — |
| ORG-02 | AGENTS-OP | Create operational MARKETING agents (total gap in Phase 10): `product-marketing-manager`, `growth-engineer`, `content-seo`, `pr-comms`, `community-manager`. Camilo (CMO) delegates to them | High | ORG-01 | High | ✅ Done | ✓ |
| ORG-03 | AGENTS-OP | Create a REVENUE/sales agent (`revenue-ops`) for Cícero (CRO) to delegate to in a B2B context | Medium | ORG-01 | Medium | ✅ Done | ✓ |
| ORG-04 | AGENTS-OP | Create agent `customer-success` + `support-engineer` (Phases 9 and 12, currently uncovered) | Medium | — | Medium | ✅ Done | ✓ |
| ORG-05 | AGENTS-OP | Create agent `release-manager` (Phase 11, coordination of the launch execution) | Medium | ORG-01 | Low | ✅ Done | ✓ |
| ORG-06 | AGENTS-OP | Separate `ux-researcher` from `ux-ui-designer` (dedicated qualitative/quantitative research) | Low | — | Medium | ✅ Done | ✓ |
| ORG-07 | AGENTS-OP | Create dedicated `business-analyst` and `performance-engineer` (previously partly covered by product-manager and qa-engineer) | Low | — | Medium | ✅ Done | ✓ |
| ORG-08 | AGENTS-C | Decide whether to promote the CHRO to its own C-level or keep it mapped to engineering-manager + engineering-coach | Low | — | Low | 💡 Decision made | — |
| ORG-09 | DOC | Deep rewrite of `[[pipeline_release_1.0]]` (mermaid, Agent/C-level column per phase, variants by size, wikilinks, remove em-dash) | High | ORG-01 | Medium | ✅ Done | ✓ |
| ORG-10 | DOC | Deep rewrite of `[[lideranca_pipeline_release]]` (named constellation, RACI, mermaid org chart, wikilinks) | High | ORG-01 | Medium | ✅ Done | ✓ |
| ORG-11 | DOC | Create this `ORG.md` (constellation + RACI + variants + pending items) and link it to the hub | High | ORG-01 | Medium | ✅ Done | — |
| ORG-12 | PROCESS | Integrate ORG into the hub `[[Standards]]` and a pointer in the vault's `[[TODO]]` | High | ORG-11 | Low | ✅ Done | ✓ |
| ORG-13 | SKILL | Create the orchestrating skill `/bigtech` that invokes Cósimo, classifies the size and returns the agent activation map. Business layer; delegates engineering to `/proj_software` (DRY) | Medium | ORG-01 | High | ✅ Done | ✓ |
| ORG-14 | PROCESS | Record the architecture decision in typed global memory + MEMORY.md pointers (global and project-local) | High | ORG-01 | Low | ✅ Done | ✓ |
| ORG-15 | PROCESS | Trigger to classify the size when starting a project: SessionStart hook `bigtech_porte_reminder.py` (reminds to run `/bigtech` in a code project without the `.bigtech-porte` marker; silences itself after classifying) | Low | ORG-13 | Medium | ✅ Done | ✓ |
| ORG-16 | AGENTS-OP | Create agent `internal-auditor` (owner of the complete AUDIT DOSSIER, "the book" of the project, e.g. `docs/auditoria/` of the site). Orchestrates the specialists per chapter of `[[AUDITORIAS]]`, consolidates the book, tracks remediation, delivers to the external auditor. Reports to Cláudio (CLO) + Narciso (CISO) + Caetano (CTO). Today only partly covered by technical-writer (writes docs, with no audit mandate) | Medium | ORG-01 | Medium | ✅ Done | ✓ |
| ORG-17 | PROCESS | Define and apply the tools policy for the agents (section 8): Read always; Grep/Glob always; Write/Edit for whoever produces or maintains an artifact; Bash for whoever executes; read-only documented as an exception. Audited the 61 agents | High | ORG-01 | Low | ✅ Done | ✓ |
| ORG-18 | AGENTS-OP | Create agent `network-engineer` (network layer: topology, BGP/OSPF routing, VLAN, subnet/IPAM, NAT, DNS/DHCP, load balancing, VPN, SD-WAN, cloud networking VPC/peering). Under Caetano (CTO), collaborates with devops-sre. Distinct from network-security-engineer | Medium | ORG-01 | Medium | ✅ Done | ✓ |
| ORG-19 | AGENTS-OP | Create agent `network-security-engineer` (network defense: firewall policy, segmentation/microsegmentation, zero-trust/ZTNA, IDS/IPS, WAF, DDoS, NAC, mTLS, east-west, network IR). Under Narciso (CISO), shares with security-engineer (AppSec). Distinct from network-engineer | Medium | ORG-01 | Medium | ✅ Done | ✓ |
| ORG-20 | TOOLING | Create manual `[[TOOLING]]` (catalog of automatable FOSS tools tool->agent->status->install, canonical kit per agent) and link the section "Tools (ALWAYS use)" in the 20 key operational agents. Survey of the system done; missing ones documented with the install command | Medium | ORG-01 | Medium | ✅ Done | ✓ |

---

## 7. What already exists vs what is missing (summary)

**Already exists (covers the pipeline):** product-manager, software-architect, tech-lead, frontend/backend/mobile-engineer, devops-sre, qa-engineer, security-engineer, data-engineer, data-scientist, ml-engineer, ux-ui-designer, visual-design-director, ux-writer, accessibility-specialist, compliance-legal, technical-writer, engineering-manager, engineering-coach, scrum-master, game-producer. Skills: proj_software, proj_jogo, create-adr, create-rfc, security-threat-model, tab_pendencias, decomposition-planning-roadmap. Hooks: no_mdash, trash-guard. Manuals: the 5 canonical ones.

**Created now:** the C-level constellation (section 2).

**Table cleared.** Everything is done: the C-level constellation (12, including Caio/CAIO added 2026-05-30), operational agents for the entire pipeline (including ux-researcher, business-analyst, performance-engineer, internal-auditor, applied-ai-engineer), the `/bigtech` skill and the size classification hook (SessionStart). The organization is complete, operational, dispatchable by command and with an onboarding trigger. The only open, non-blocking decision: ORG-08 (CHRO mapped to engineering-manager/coach, with no dedicated C agent for now).

**Recent addition: visual-design-director (Product, UX and Design).** Visual design director: leads high-fidelity rendered design (HTML and CSS mockups opened in the browser, iterated per section with screen capture, until they become a versioned spec of tokens in the light and dark themes, with handoff). Produces in Phase 3 (Design), under Capitolino (CPO), and aligns the handoff with Caetano (CTO). Distinct from ux-ui-designer (journey, flows, wireframe and textual design system) and from art-director (visual identity, mood board and style guide), because here the result is a pixel rendered and validated in the browser. Complements ux-writer, ux-researcher and accessibility-specialist; delegates the implementation to frontend-engineer.

---

## 8. Tools policy for the agents

Rule for defining the `tools:` field of any agent (existing or new). Audited across the 61 agents on 2026-05-28.

| Tool | Who receives it |
|---|---|
| **Read** | **Everyone, always.** No exception. |
| **Grep, Glob** | Everyone, always (navigation and search). |
| **Write** | Whoever **produces an artifact** (doc, PRD, ADR, spec, report, code, config). |
| **Edit** | Whoever **maintains/reviews an existing artifact** in place (iterates a PRD, amends ORG, fixes ToS, edits code). |
| **Bash** | Whoever **executes** (engineering, devops, performance, diagnostics, qa). |
| **WebFetch, WebSearch** | Whoever **researches external sources** (most of them). |
| **TodoWrite** | Whoever **plans a multi-step task**. |

**Read-only agents (documented, not a bug):** they receive only read tools, with no Write or Edit, and use effort low only when the task is to search or list; the reviewer and the auditor use the effort of their group.
- `linux-diag`: read-only diagnostic contract (NEVER fixes/installs/edits). No Write, no Edit; keeps Bash only for read commands.
- `revisor-textual`: reviews existing text without editing; in apply-fixes mode, returns the diff of the critical fixes to an agent with write access to apply. No Write, no Edit, no Bash.
- `internal-auditor`: scopes, classifies and consolidates the audit book without editing; whoever writes to `docs/auditoria/` is an agent with write access, and the scanning kit runs with the specialists of each chapter. No Write, no Edit, no Bash.

**Audit result:** Read 61/61, Write 59/61, Edit 60/61. Every agent that produces or maintains an artifact has Read+Write+Edit; only the read-only agents above are left out, by design. When creating a new agent, follow this table.

At the end of the wave, look at `/usage` by agent type. At the end of each milestone, run `/memo_persistente` and `/clear`, because the next milestone starts with the memory recorded and the context cleared.

---

## 9. Links

- [[Standards]] · [[CLAUDE]] · [[TODO]]
- [[pipeline_release_1.0]] · [[lideranca_pipeline_release]]
- [[CONTRACT]] · [[TESTES]] · [[AGILE]] · [[DEPLOY_CHECKLIST]] · [[AUDITORIAS]] · [[TOOLING]]
- [[Projects]] · [[Areas]] · [[Resources]]
- In each project, the `CLAUDE.md` at the root defines the local preferences, and the `TODO.md` at the root keeps the queue of local pending items.
