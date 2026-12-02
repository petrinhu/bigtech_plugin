<!--
  docs/house sync
  origem: vault claudebrain / CLAUDE.md
  sync_date: 2026-12-01
  hmac_vault_sha256: 083f601dff7b20e1343da79460941533f38a02bc01458c0d4f32f27e78f14635
  transformacoes: T1=0 T2=0 T3a=1 T3=0 T4=0 T5=4 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# CLAUDE.md — Second-brain vault

Loads automatically in any Claude Code session whose CWD is at the vault root. Content in separate docs.

## Docs

- perfil.md — dev profile, stacks, focus.
- vault-rules.md — vault scope, note style, `/Projects/` exceptions.
- wikilinks-manuais.md — `[[X]]` resolution + 5 canonical manuals (CONTRACT, TESTES, AGILE, DEPLOY_CHECKLIST, AUDITORIAS).
- para-structure.md — Projects/Areas/Resources/Inbox/Journal/Archive + pending items + permissions.

## Bigtech-style organization (agent constellation)

- [`ORG.md`](ORG.md) — governance manual: C-level constellation (Celso/Capitolino/Caetano/Camilo/Cosmo/Narciso/Cândido/Caio/Confúcio/Cícero/Cláudio + Cósimo/Chief of Staff), RACI, pipeline variants by size, tools policy for the agents (section 8), ORG pending-items table (canonical).
- [`pipeline_release_1.0.md`](pipeline_release_1.0.md) — 12-phase pipeline (idea to 1.0) with agent and C-level per phase.
- [`lideranca_pipeline_release.md`](lideranca_pipeline_release.md) — C-level leadership theory and the named constellation.
- [`TOOLING.md`](TOOLING.md) — 6th manual: FOSS tools automatable by agents (catalog + status have/download + install command + canonical kit). Operational agents have a section "Tools (ALWAYS use)".
- Skill `/bigtech` assembles the team via Cósimo (classifies size, anti over-engineering); delegates engineering to `/proj_software`.
