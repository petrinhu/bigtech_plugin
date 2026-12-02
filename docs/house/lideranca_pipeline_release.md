<!--
  docs/house sync
  origem: vault claudebrain / lideranca_pipeline_release.md
  sync_date: 2026-12-02
  hmac_vault_sha256: 5cc0c2094619f93ca840129448c63d45f229ad3c6d9b56398cd28c8ceaff021f
  transformacoes: T1=0 T2=0 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# Who Leads the Release Pipeline? Map of C-Levels and the Constellation of Agents

> Short answer: **no single C-level leads the whole pipeline**. The CEO coordinates strategically; CPO, CTO and CMO lead each major block operationally. CIO **is not** the right role for digital products. This document maps the leadership theory and its materialization in the constellation of Claude agents.

Detailed pipeline: [[pipeline_release_1.0]]. Governance and pending items: [[ORG]]. Hub: [[Standards]].

---

## 1. The classic division in mature companies

The pipeline crosses three domains: what to build, how to build it, how to sell it. Each one historically has its own separate C-level.

### 1.1. The three operational pillars

| C-Level | Agent | Question it answers | Phases it leads | Teams under command |
|---|---|---|---|---|
| **CPO** | Capitolino | What and why to build? | 0, 1, 2, 3, 12 | PMs, Designers, UX Research |
| **CTO** | Caetano | How to build technically? | 4, 5, 6, 7, 8, 9 | Engineering, Architecture, SRE, Security |
| **CMO** | Camilo | How to sell and communicate? | 10, part of 11 | Marketing, Growth, PR, Content |

### 1.2. The coordinator

| C-Level | Agent | Role |
|---|---|---|
| **CEO** | Celso | Aligns the three pillars into a single direction, arbitrates trade-offs, reports to the board |

The CEO leads the whole pipeline as **strategic coordinator**, not as operational executor of each phase.

---

## 2. Organization chart of the constellation

```mermaid
graph TD
    CEO["Celso (CEO)\nstrategy"]
    CoS["Cósimo (Chief of Staff)\nroutes pipeline, anti-over-engineering"]
    CPO["Capitolino (CPO)\nproduct, design, research"]
    CTO["Caetano (CTO)\nengineering, architecture, SRE"]
    CMO["Camilo (CMO)\nmarketing, growth, PR"]
    COO["Cosmo (COO)\ncross-functional execution"]

    CEO --- CoS
    CEO --> CPO & CTO & CMO & COO
    CPO --> P1["Phases 0-3, 12"]
    CTO --> P2["Phases 4-9"]
    CMO --> P3["Phases 10-11"]
```

**Textual alternative to the chart above** (equivalent to the diagram, for screen readers): at the top is **Celso (CEO)**, with **Cósimo (Chief of Staff)** beside him as the routing pair. The CEO oversees the four C-levels in the diagram: **Capitolino (CPO)**, **Caetano (CTO)**, **Camilo (CMO)** and **Cosmo (COO)**. Each of the first three leads a block of phases: the CPO takes phases 0 to 3 and 12; the CTO takes phases 4 to 9; the CMO takes phase 10 and part of 11. The COO coordinates cross-functional execution, mainly in phases 6 to 11.

Complementary C-levels (Narciso/CISO, Cândido/CDO, Confúcio/CFO, Cícero/CRO, Cláudio/CLO) join depending on the size and type of product. Full map in [[ORG]] section 2.

---

## 3. Why the CIO does not lead digital products

The confusion between CTO and CIO is frequent because both deal with technology. The line that separates them is the **customer**.

| Role | Focus | Customer | Example |
|---|---|---|---|
| **CTO** (Caetano) | Product the company **sells** | External end user | Architecture of the SaaS, mobile app, public API |
| **CIO** | Systems the company **uses** | Internal employee | ERP, CRM, corporate email, VPN, helpdesk |

### Where the CIO is central
Traditional industry, retail, banks, insurers, government: technology **supports** the business but does not **be** the business.

### Where the CIO is peripheral or nonexistent
SaaS, digital product startups, app companies: the CTO dominates; the CIO, if it exists, is an administrative figure.

**Conclusion:** for an application release pipeline, the **CTO** (Caetano) is the right technical leadership. **CIO** is the wrong answer. That is why there is no CIO agent in the constellation.

---

## 4. Complementary C-levels in the pipeline

| C-Level | Agent | Meaning | Where it fits |
|---|---|---|---|
| **COO** | Cosmo | Chief Operating Officer | Cross-functional execution, Phases 6 to 11 |
| **CISO** | Narciso | Chief Information Security Officer | Phase 8; reports to Caetano or Celso |
| **CDO** | Cândido | Chief Data Officer | Data as an asset (analytics, ML); governance |
| **CFO** | Confúcio | Chief Financial Officer | Budget of each phase, pricing (Phase 10) |
| **CRO** | Cícero | Chief Revenue Officer | B2B SaaS: sales + part of GTM |
| **CLO** | Cláudio | Chief Legal Officer / General Counsel | Legal documents, LGPD, contracts (Phase 8) |
| **Chief of Staff** | Cósimo | Pipeline router | Classifies size, activates the team, anti-over-engineering |

In large structures, VPs sit below the C-levels (VP of Engineering under the CTO, VP of Product under the CPO, etc.).

---

## 5. Real configurations by stage (project size)

In practice, **Cósimo (Chief of Staff)** recommends this: he proposes the pipeline variant, and the user decides. See [[ORG]] section 5 and the section "Pipeline variants by size (anti over-engineering)" of [[pipeline_release_1.0]].

### 5.1. Early size, small project (minimalist) -> Pipeline-Early
The project is small (low complexity, criticality and scale), regardless of how many people lead it. The constellation of agents covers all roles (CEO, CPO, CTO, CISO, CMO); the human headcount (1 or more) does not define the size. Agents active by default: Celso and Caetano; the others stay dormant, activated by criticality (health data keeps Narciso and Cláudio active) or by increasing complexity. Common among technical-domain founders (doctor-developer, lawyer-developer) and in internal projects of reduced scope.

### 5.2. Early size, early stage (2 to 20 people) -> Pipeline-Lean
- **a) Single technical founder**: CEO + CTO in the same person; the first senior hire is usually a PM or Marketing.
- **b) Founding duo (most common)**: the CEO handles product/market/business, the CTO handles engineering/infra. Works up to about 50 people.
- **c) Founding trio**: CEO + CTO + (CPO or CMO). Robust when the three domains are equally critical.

### 5.3. Scale size (50 to 500 people) -> Pipeline-Padrão
CEO + CPO + CTO + CMO consolidated. The COO joins when cross-functional operations become complex. The CISO appears with regulatory concern.

### 5.4. Bigtech size (500+ people) -> Pipeline-Completo
The whole constellation: CEO, COO, CFO, CTO, CPO, CMO, CISO, CDO, CHRO, CLO. Each with VPs and directors. The pipeline branches across multiple products, each with its own PM and Eng Manager.

---

## 6. RACI: who answers for each phase

R = Responsible, A = Approver, C = Consulted, I = Informed. Full matrix in [[ORG]] section 4.

| Phase | Main responsible | Support |
|---|---|---|
| 0. Ideation | Celso (CEO) | Capitolino (CPO) |
| 1. Discovery | Capitolino (CPO) | Celso, Camilo |
| 2. Definition | Capitolino (CPO) | Caetano (feasibility) |
| 3. Design | Capitolino (CPO) | — |
| 4. Architecture | Caetano (CTO) | Narciso (CISO) |
| 5. Eng Setup | Caetano (CTO) | — |
| 6. Development | Caetano (CTO) | Capitolino (prioritization), Cosmo (COO) |
| 7. QA | Caetano (CTO) | — |
| 8. Security/Compliance | Narciso (CISO) / Cláudio (CLO) | General Counsel, DPO |
| 9. Beta | Capitolino + Caetano | Customer Success |
| 10. GTM | Camilo (CMO) | Capitolino, Celso, Cícero (CRO) |
| 11. Release 1.0 | Celso coordinates, Caetano + Camilo execute | Everyone |
| 12. Post | Capitolino (CPO) | Caetano (stability), Camilo (growth) |

---

## 7. Leadership anti-patterns

1. **CIO confused with CTO** in a product company.
2. **CTO without CPO**: engineering builds the right things that nobody wants.
3. **CPO without CTO**: a well-designed product that is not feasible.
4. **CEO accumulating everything** in a large company: becomes a decision bottleneck.
5. **CMO joining too late**: product ready without a narrative, the launch dies.
6. **Technical founder refusing to hire a CMO**: "if the product is good, it sells itself." It does not.
7. **CISO too subordinate**: security turning into a checkbox leads to a leak.
8. **Leadership over-engineering**: naming 10 C-levels for a small/early project. Cósimo prevents this.

---

## 8. Executive summary

> The question "who leads the pipeline?" has three layered answers:
>
> 1. **Strategically**: Celso (CEO), who aligns product, technology and market.
> 2. **Operationally**: the trio Capitolino (CPO), Caetano (CTO), Camilo (CMO), each leading their block of phases.
> 3. **In a small project or early stage**: the roles are covered by the constellation of agents; what changes is which C-levels to activate and where to delegate first when complexity grows, recommended by Cósimo (Chief of Staff) and decided by the user.
>
> **CIO is not the answer** for digital products: it handles internal corporate IT, not the product sold.

---

## Appendix: C-level acronym glossary

| Acronym | Meaning | Agent | Domain |
|---|---|---|---|
| CEO | Chief Executive Officer | Celso | General strategy, board |
| COO | Chief Operating Officer | Cosmo | Cross-functional operations |
| CFO | Chief Financial Officer | Confúcio | Finance |
| CTO | Chief Technology Officer | Caetano | Product technology |
| CIO | Chief Information Officer | (no agent) | Internal corporate IT |
| CPO | Chief Product Officer | Capitolino | Product and UX |
| CMO | Chief Marketing Officer | Camilo | Marketing and GTM |
| CRO | Chief Revenue Officer | Cícero | Revenue and sales |
| CISO | Chief Information Security Officer | Narciso | Security |
| CDO | Chief Data Officer | Cândido | Data and analytics |
| CLO | Chief Legal Officer | Cláudio | Legal |
| Chief of Staff | Pipeline router | Cósimo | Anti-over-engineering, team activation |
| CHRO | Chief Human Resources Officer | (engineering-manager/coach) | HR |

---

## Links

- [[ORG]] · [[pipeline_release_1.0]]
- [[Standards]] · [[CONTRACT]] · [[TESTES]] · [[AGILE]] · [[DEPLOY_CHECKLIST]] · [[AUDITORIAS]]
- [[CLAUDE]] · [[TODO]]

*Reference document on leadership structure in a digital product pipeline. Adapt to size, stage and culture, via Cósimo.*
