---
name: eficacia
description: 'Applies efficacy, the most useful work for the least spend, to Claude Code sessions, either in a dedicated management session or in a project session that self-manages. Use when the user invokes /bigtech:eficacia, says "abra uma sessão de gerência", "gerencie as sessões", "a sessão parou esperando resposta", "a gerência gasta sem produzir", "autogerencie este projeto", "ligue o monitor dos agentes", "olhe os agentes", "vigie se os agentes pararam" (in English: open a management session, manage the sessions, the session stopped waiting for an answer, management spends without producing, self-manage this project, turn on the agent monitor, watch the agents, watch whether the agents stopped), or asks about availability, productivity, management overhead or the cost of delay. Modes `--gerente` (a system timer, no model, watches the sessions, and the manager only decides on a deviation), `--projeto` (pre-flight, queue and keep going, report by exception), `--sessao` (in-session agent monitor, 5-minute tick via ScheduleWakeup, no systemd) and `--status` (the efficacy equation, default); the old form without the dash (gerente, projeto, status) also works. The timer needs `systemd --user`; `--sessao` does not. Outputs in pt-br.'
argument-hint: "[--gerente|--projeto|--sessao|--status]"
---

# eficacia

Goal: the most useful work for the least spend. Read [references/eficacia.md](references/eficacia.md) before the first use: it has the problems that gave rise to the skill, the equation, the detectors (V verified, A to verify), the 3 decision classes and the spend diet. This file only says what to do in each mode. Default argument: `--status`. Old form accepted: `gerente`, `projeto` and `status`, with the same effect.

The `vigia.sh` script has no model: `bash ${CLAUDE_SKILL_DIR}/bin/vigia.sh <subcommand>`, with `check [--dry-run]`, `status`, `instalar [--intervalo MIN]`, `remover`, `registrar "<texto>"` and `entregar [--projeto <raiz>]`. Optional config at `${XDG_CONFIG_HOME:-$HOME/.config}/bigtech/eficacia.json` (`esperadas`, `limiar_espera_min`, `limiar_travada_min`, `limiar_ociosa_min`). A session `idle` for longer than `limiar_ociosa_min` is reported as the deviation `OCIOSA`, never as `ocupada`.

## `--gerente`: dedicated management session

1. Check the timer with `systemctl --user is-active bigtech-eficacia.timer`. If it is not active, offer `vigia.sh instalar` and install only with the leader's yes. The cadence is theirs: do not change it without their approval.
2. Take to the leader through AskUserQuestion, in one block, only what is missing: the expected sessions (the `esperadas` list in the config) and the account's usage %, to measure efficacy.
3. Before the leader leaves, do the pre-flight on the sessions (`--projeto` mode, step 1). The "leader asleep" flag is not set by this skill: it comes from `/autopilot --sleep`. When the leader is back, run `vigia.sh entregar --projeto <raiz>` and deliver a single summary: all pending decisions in a batch, each with its recommendation.
4. Operate by exception. Each answer the management has for a session goes to it by SendMessage, never only on this screen. The timer alerts the phone on each new deviation, but does not wake this session (A, see the reference). When called, read the state with `vigia.sh check --dry-run` and handle only the `desvio` lines, each one once. An ordered stop is never a deviation: do not resume it without an order from the leader.
5. Read the waiting question before classifying it, decide by the 3-class matrix and route by presence. Class 1 (cheap tie-break and reversible choice): the session decides alone. The C-level, which is expensive (opus), only enters on a real technical doubt. With the "leader asleep" flag, the doubt goes to the domain's C-level, which decides and records it for ratification; with the leader awake, it goes to them. A commit blocked by the permission classifier, permission, rule or law, spend, irreversible action, GPU, merge, tag and deploy belong only to the leader: they go to the pending items with a recommendation.
6. Follow the spend diet: a single cycle (do not run `--sessao` alongside the timer), a short tick prompt that points to memory, no ListAgents or `docker ps` in routine, and reporting only when something changes and requires action.

## `--projeto`: the project session self-manages

1. Do the pre-flight before the leader goes to sleep: list the decisions you foresee needing and bring them together in a single AskUserQuestion; and mark the next TODO.md items, so there is work when the session is left without the leader.
2. Queue and keep going. Before asking, know whether the leader sleeps: the hooks decide it from the project's autopilot flag v2 (through `skills/autopilot/bin/estado.py`), so do not check any file yourself. While the leader sleeps, a class 2 doubt goes to the domain's C-level, and a class 3 question goes to the pending items (the INBOX of `TODO.md`, if there is one), with your recommendation, BEFORE blocking; then switch work. When the next slice depends on the question awaiting the leader, follow three exits, in this order: (1) take an item that does not depend on it, via the Pré-requisito column of `TODO.md` (another wave or group, test or doc of the part done, or the wave's cleanup); (2) if the choice is reversible, follow the recommended option you left in the queue, on its own branch, with no merge, no push to main and no tag, for the leader to approve or discard in the morning; never do this with what is irreversible (deploy, permission, deleting data, key rotation, schema, secret); (3) if nothing is left, stop for real, because stopped without work spends nothing.
3. Report by exception: speak only when something changes and requires action.
4. Use up to 4 agents at the same time, with no two on the same file, the same git index or the same heavy job.
5. Run heavy work only through `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado`, if it exists in the user's configuration; it already keeps cores 0 and 1 free and applies the memory and process ceiling and `nice -n 19`, so add nothing on top. Without it, nothing serializes heavy jobs across sessions: the fallback in section 11 of [`hardware-resource-limits`](../../docs/principles/hardware-resource-limits.md) only caps each job, with `timeout` and `nice -n 19`.
6. When closing each wave, clean up your own builds and unused temporary files, without waiting to be charged.
7. To pause, run `/memo_persistente` (optional skill, outside the plugin) and mark the ordered stop, so the pause does not become a deviation; when resuming, unmark it. The commands are in the reference.

## `--sessao`: in-session agent monitor

Use when there is no timer (a machine without systemd --user, or the timer not installed) or when you need to act inside the session: with autonomous mode on, find out why the main and the agents stopped and resume them. A 5-minute tick via `ScheduleWakeup`, a 7-day deadline, and it dies with the session. With `bigtech-eficacia.timer` active, it does not arm the cycle and suggests `--gerente`. Subcommands `--sessao`, `--sessao --off`, `--sessao --status` and `--sessao --tick`; the full procedure is in [references/sessao.md](references/sessao.md). Read it before turning it on.

## `--status`

Run `vigia.sh status` and show, per session and in total for the last 24 h:

- **Availability:** the `disponibilidade` column (fraction of the passes in which the session was busy, running a command (`executando`, status `shell`) or recently idle, excluding ordered stops; an `OCIOSA` deviation, idle past `limiar_ociosa_min`, counts as not available).
- **Cost of delay:** the measured part is the `esperando_min` column.
- **Productivity** (accepted deliveries ÷ total spend) and **management overhead** (management spend ÷ production spend, target close to zero): the script does not measure them; build them with the accepted deliveries in the period and with the usage % the leader reports.
- **Efficacy = Availability × Productivity.**

Always say that the usage % comes from the leader: the session does not see it.

## "Leader asleep" lock

The sleep state is the leader's autopilot flag v2 for the project, set by `/autopilot --sleep`. This skill never creates, reads or removes that flag file. The three hooks ask the read-only gate `skills/autopilot/bin/estado.py` for the verdict. Only a valid flag with level on or yolo, `dormindo` true and an open 10 h window counts as sleeping. Any other verdict, and any reader failure, is fail-open: the hooks do nothing new. While the project sleeps, `bin/hook_lider_dormindo.sh` (PreToolUse, AskUserQuestion) denies the question and records it in `<estado>/fila.md` with the project root; `bin/hook_permissao.sh` (PermissionRequest) denies the request and records it as `PERMISSAO: <ferramenta> <resumo>`; and `bin/hook_fim_turno.sh` (Stop) blocks the end of the turn once, with no loop when `stop_hook_active` is true. All three are registered in the plugin's `hooks/hooks.json`. `vigia.sh entregar --projeto <raiz>` delivers and archives only the queue items whose project root is `<raiz>`, and the items with no root wait for the plain `vigia.sh entregar`, which delivers the whole queue. `vigia.sh registrar "<texto>"` records a C-level decision in `decisoes_clevel.md`. `vigia.sh check` alerts the phone of every new deviation, because the separate night pile was tied to the old sleep marker and went away with it. `vigia.sh status` shows tokens and deliveries per session in the last 24 h. Delivery never touches the flag, and its output comes without control characters. A reminder in a prompt or in memory does not hold: the fix is mechanical and preventive.

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.
