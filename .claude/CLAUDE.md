# CLAUDE.md - proj_exemplo (local session)

> Preferences and context of **this repository**. The house's universal preferences live in `~/.claude/CLAUDE.md`.  
> **Does not** rewrite [LLM.md](../LLM.md) (the plugin's installation script).

## Identity

| | |
|---|---|
| Product | **bigtech** plugin for Claude Code |
| Package version | **3.0.0** (`plugin.json`, `marketplace.json` and `bigtech-completo`). Each new tag ships with green CI and the leader's OK at the time |
| Campaign 2026-08-16 | **CLOSED** - tag `campanha/2026-08-16-fechada` |
| Package | 71 agents (12 C-level + 59 operational), 16 skills, TDD + governance hooks |
| License | Apache-2.0 |
| Author | petrinhu |

**Current release line:** 3.0.0 (tag `v2.11.0` exists; `v3.0.0` is the current release line and ships with green CI on main and the leader's OK); before it, the tags `v2.11.0`, `v2.10.0`, `v2.9.0`, `v2.8.1`, `v2.8.0`, `v2.7.0`, `v2.6.0`, `v2.5.0`, `v2.4.3`, `v2.4.2`, `v2.4.1`, `v2.4.0`, `v2.3.15`, `v2.3.14`, `v2.3.13`, `v2.3.12`, `v2.3.11`, `v2.3.10`, `v2.3.9`, `v2.3.8`, `v2.3.7`, `v2.3.6`, `v2.3.5`, `v2.3.4`, `v2.3.3`, `v2.3.2`, `v2.3.1`, `v2.3.0`, `v2.2.3`, `v2.2.2`, `v2.2.1`, `v2.2.0`, `v2.1.2`, `v2.1.1`, `v2.1.0` and `v2.0.0`. The 2026-08-16 campaign closed at tag `campanha/2026-08-16-fechada`.  
Before citing a count from this page (agents, skills, version), check it in the repository.

GitHub release: https://github.com/petrinhu/bigtech_plugin/releases/tag/campanha/2026-08-16-fechada  
Report index: [docs/campanha/README.md](../docs/campanha/README.md)

## Post-campaign status

- The 2026-08-16 improvement campaign **is not** in “PHASE 0 in progress”.
- Deliveries BT-0..BT-9 + TST-BT-1 + AUD-BT-1 closed in the repo (GitHub-only, multi-OS CI, ADR SoT, early size tier, dual-authority inventory/plan, drift gate, evals, branch protection, house manuals).
- **Next (optional, not automatic):** `~/.claude` cutover canary per [docs/campanha/2026-08-16-dual-authority-cutover-plan.md](../docs/campanha/2026-08-16-dual-authority-cutover-plan.md) - only with an explicit order from the leader.
- **No destructive cutover** of global agents/skills/hooks/settings without a canary + authorization in context.

## Session mode (orchestration)

When the main thread/orchestrator is in campaign or release mode:

1. **Only** interacts with the leader, **dispatches agents** within the ceiling of the user's instructions and **verifies** deliveries.
2. **Does not implement product** (code, campaign docs, mechanical inventory, patches) in the main thread.
3. Implementation, inventory and artifacts = **always a specialist subagent** (role resolved at spawn).

See also the feedback memory: `feedback_main_orquestrador_only` (mirrored in Claude's project memory).

## Models (inherited, no hardcoded generation)

**Do not** write model version slugs (“4.5”, “4.6”, “Sonnet 4”, “Opus 5”) in operational
prose. The agents use `model: inherit`: they inherit the model of whoever dispatches them. Whoever
dispatches chooses the model, within the user's rules. The concrete ID is resolved **only at
spawn time**, by consulting the host's live catalog.

## Campaign runbook (historical archive)

**Canonical for the 2026-08-16 batch:** [PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md](../docs/campanha/PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md)  
PHASE 0 and the BT-* waves are **closed**; the plan remains as a record, not as “in progress”.

## Pending items

- Local table (if it exists): `TODO.md` (working file).
- Planning skill: **`tab_pendencias`**, which now comes in the plugin itself (`skills/tab_pendencias`).
- Reference health of the tab campaign (do not reopen without re-measuring): 59 ✅, 1 🔄 (N9), 9 🔍 legacy OS/TOOL, INBOX 0; wiring **LIGADO_OK** in v1.2.x.

## Manuals and docs

1. **claudebrain vault** (house authority, if present on this machine): `CONTRACT.md`, `TESTES.md`, `AUDITORIAS.md`, `AGILE.md`, `DEPLOY_CHECKLIST.md`, `ORG.md`, `TOOLING.md`, `pipeline_release_1.0.md`, `lideranca_pipeline_release.md`, `Standards.md` at the vault root.
2. **Copy in the product:** `docs/house/` (manuals synced during the campaign). The vault prevails in a material conflict; material divergence → classify and escalate to the leader.
3. Plugin docs: `docs/`, README, SECURITY, LLM.md (install), `docs/campanha/` (2026-08-16 reports).

## Prohibitions (permanent, product / cutover)

- **No merge into main, tag, deploy or release** without the user's explicit authorization in context. Push to a working branch follows the user's rules.
- **No destructive cutover** of `~/.claude` (agents/skills/hooks/settings) **before the canary** and the leader's order.
- **Dual authority / classification** of a vault×plugin difference: `CORE-GENERIC` | `PERSONAL-OVERLAY` | `STALE` | `INTENTIONAL-EXCLUSION` - never delete a difference just to “make them equal”.
- Subagents **do not** push unless a brief authorizes push/tag in this slice. The main thread re-verifies claims; an agent's report ≠ proof.
- Do not edit secrets (`settings.json` with tokens, credentials).

## Git host

- **GitHub, sole and official:** `https://github.com/petrinhu/bigtech_plugin` - `origin` points to this host.
- **BT-3 ✅** (`origin` GitHub; `.forgejo` absent; 0 `codeberg.org` in product paths).
- **BT-4 ✅** (`.github/workflows/ci.yml` multi-OS: ubuntu/windows + debian/fedora/arch + gitleaks).
- **AUD-BT-1 ✅** (W7): `docs/campanha/2026-08-16-aud-bt1-campaign-audit.md` - APPROVED 96/100. No cutover of `~/.claude`.
- PHASE 0 snapshots (`docs/campanha/phase0-metrics-before.json` and the baseline md) preserve the **before** measurement as historical proof; they are not operational instructions.

## Reopen (claude --resume)

In this cwd:

1. Read **this** `CLAUDE.md`.
2. If you need the batch's history: runbook [PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md](../docs/campanha/PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md) + [docs/campanha/README.md](../docs/campanha/README.md).
3. Snapshot: `~/.claude/projects/<projeto-do-cwd>/memory/project_session_atual.md`.
4. Confirm `git rev-parse HEAD` and the tags `campanha/*` / `bigtech--v0.2.0`.
5. Main thread in orchestrator-only mode when running multi-agent; dispatch agents within the ceiling of the user's instructions; do not implement product in the main thread.

## Note (do not change LLM.md for a campaign)

`LLM.md` remains the plugin's **installation script** for an agent that installs the marketplace. The context of the **2026-08-16 campaign (closed)**, dual-host and orchestration rules stay **here** and in the project memories - not in the install script.
