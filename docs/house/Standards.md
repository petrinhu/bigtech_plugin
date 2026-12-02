<!--
  docs/house sync
  origem: vault claudebrain / Standards.md
  sync_date: 2026-12-01
  hmac_vault_sha256: 95cbda6ed863162d9138021292e07296644c3c2c87a17a5ab028711e10c02ff6
  transformacoes: T1=1 T2=0 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# Standards & Reference Manuals

Canonical hub of the vault. The official manuals live at the **root** (this directory). Stable copies mirrored in [[Resources/Standards]].

## Main Manuals (root, canonical)

- [[CONTRACT]] : AI Coder Contract (code standards, SOLID, Clean Code, Git, RFC 2119)
- [[TESTES]] : Complete Guide to Testing, Quality and Auditing (T1-T15, A1-A13)
- [[AGILE]] : Agile Methodology (Manifesto, Scrum, Kanban, PDCA, INVEST)
- [[DEPLOY_CHECKLIST]] : 7-phase checklist for irreversible deploys, only for login, permission, token, secret, data deletion, database schema and key rotation
- [[AUDITORIAS]] : C++/Python/Web checklists with CRITICAL, IMPORTANT or COSMETIC priority
- [[TOOLING]] : Automatable FOSS tools for the agents (tool->agent catalog, have/download status, install command, canonical kit per agent)

## Organization and Pipeline (agent constellation)

- [[ORG]] : Bigtech-style organization in Claude (C-level constellation Celso/Capitolino/Caetano/Camilo/Cosmo/Narciso/Cândido/Confúcio/Cícero/Cláudio + Cósimo Chief of Staff, RACI, pipeline variants by size, pending-items table)
- [[pipeline_release_1.0]] : Complete 12-phase pipeline (idea to 1.0), with the agent and C-level owner for each phase
- [[lideranca_pipeline_release]] : C-level leadership theory and how it becomes the agent constellation

## Stable mirrors

- [[Resources/Standards/CONTRACT]] · [[Resources/Standards/TESTES]] · [[Resources/Standards/AGILE]] · [[Resources/Standards/DEPLOY_CHECKLIST]] · [[Resources/Standards/AUDITORIAS]]

## How to use with Claude

New session: the root [[CLAUDE]] already injects the 5 manuals as mandatory. No need to repeat them in the prompt. Agent pause and resume: [[CONTRACT]] 10.7, "Pause and resume".

## PARA structure (configured)

- [[Projects]] : 16 active projects (C++/Qt, Python, Web, embedded)
- [[Resources]] : reusable reference ([[Resources/Standards]], [[Resources/Livros]], [[Resources/Snippets]], [[Resources/Prompts]], [[Resources/Datasets]])
- [[Inbox]] : quick capture before triage (triage weekly)
- [[Journal]] : dated notes ([[Journal/daily]] + [[Journal/eventos]])
- [[Archive]] : closed projects / areas / resources

Each folder has its own `_README.md` explaining its scope and note standard.
