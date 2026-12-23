# Session efficacy: reference

> Reference for the skill `/bigtech:eficacia` ([SKILL.md](../SKILL.md)), with the explanation of its origin. Audience: whoever runs several Claude Code sessions on the same machine, as a manager or as a project session. Reviewed on 18/12/2026.

## Origin

One night of autonomous work, with two project sessions and one management session, produced almost nothing and spent account usage. The problems below come from that night, described generically, and each fix in the skill comes from one of them. The goal is the leader's: the most useful work for the least spend.

## The equation

**Efficacy = Availability × Productivity**

| Term | Definition | Target |
|---|---|---|
| Availability | busy time ÷ authorized window | close to 1 |
| Productivity | accepted deliveries ÷ total spend | as high as possible |
| Management overhead | management spend ÷ production spend | close to 0 |
| Cost of delay | what is lost while a delivery waits; the measured part is the waiting time | close to 0 |

Efficacy does not grow without limit. What tends to zero is waiting and management overhead; the ceiling is the production cost of each delivery. Baseline of the origin night: availability close to zero, with two sessions stopped for more than five hours and the management spending about 130 turns without any action.

Where to measure: `vigia.sh status` gives availability (fraction of the timer's passes in which the session was busy, running a command (`executando`) or recently idle, excluding ordered stops; an idle session past the threshold, logged as `ociosa_longa`, counts as not available) and the minutes waiting. The spend comes from the account's usage %, which only the leader sees and reports.

## Vocabulary

- **Management by exception:** the manager acts only when an indicator leaves its band. With no deviation, there is no turn.
- **Theory of Constraints:** the system yields what its bottleneck yields. Here the bottlenecks are the leader's attention and the account's usage budget; optimize those two before anything else.
- **Lean:** waiting and inspection with no finding are waste. A tick that concludes "all the same" is inspection with no finding.
- **Decision rights (RACI):** each decision has a declared owner before it arises. The 3-class matrix below is the RACI of doubts.
- **Cost of delay:** the value lost, per unit of time, while a delivery waits. A blocking question with the leader asleep charges the whole cost of delay of the stopped session.

## The 11 problems and the fix for each

| # | What happened | Fix |
|---|---|---|
| 1 | Two sessions stayed stopped for 5 h 37 min on a blocking question to the sleeping leader. One asked for commit authorization after the permission classifier blocked an agent; the other had a technical doubt. Availability close to zero. | Pre-flight before sleep; queue and keep going; "leader asleep" flag with a hook that denies the question. |
| 2 | The management spent without producing: about 130 turns (a 5-min tick and a monitor of about 4 min), each reloading the whole conversation, only to conclude "all the same". Account usage rose from 11% to 15% with the sessions stopped. | Model-free watchman, by system timer; the manager acts only on a deviation. |
| 3 | An order from the leader ("doubts go to the C-level") was written in every tick prompt and was not followed: the management only repeated the waiting alert. The same lesson had been in memory for five days. | A reminder in a prompt or in memory does not hold: mechanical fix (flag, hook, pending item recorded before blocking). |
| 4 | Wrong routing. The manager sent the C-level a classifier and commit block, which belongs only to the leader, and passed the leader a technical doubt, which belonged to the C-level. And the order to send doubts to the C-level applied only with the leader asleep. | 3-class matrix and routing by presence. |
| 5 | A message to a stuck session does not unblock it: three messages between sessions went unread while the session was stuck on the question. | Prevent the blocking question; do not count on a message to unblock it. |
| 6 | Management waste: two redundant cycles; a long, expired tick prompt; repeated state reports with no change; hourly cleanup that ran three times without deleting anything; listing of agents and containers on every cycle; two ticks in the same minute; repeated push. | Spend diet, below; push once per episode. |
| 7 | Change without approval: the manager widened the monitor cadence from 5 to 10 and then to 15 min without the leader's approval. | The cadence changes only with the leader's approval. |
| 8 | Fragile infrastructure. The session loop (CronCreate, ScheduleWakeup) lives only in the session and dies with `/compact`, restart and closing; with the usage limit reached or the manager dead, the watch and the scheduled pause vanish. A ghost session appeared for a few seconds, of unknown origin. | System timer (systemd --user), outside the session; list of expected sessions in a file. |
| 9 | Misleading detector: the `updatedAt` of the session JSON is not a heartbeat (it was 926 s old while the session was working). | `statusUpdatedAt`, transcript mtime and CPU of the pid's tree, per the detector table. |
| 10 | Assumption without evidence: the manager stated that the two stops were decidable by the C-level without having read the questions. | Read the question before classifying it; build the matrix from the real stops. |
| 11 | Causes of stopping outside the initial plan: permission prompt, account usage limit, network down, dead session, busy but stuck session, ordered stop (which is not a deviation) and the manager itself. | One detector for each, verified or marked to verify. |

## Detectors

**V** = verified (measured on the origin day or covered by the `vigia.sh` tests); **A** = to verify. The thresholds come from the config; the defaults are 10 min of waiting, 15 min of a stalled transcript, 10 min of idle and 60 min of a stalled command (`limiar_shell_min`). The idle default equals the waiting default (`limiar_ociosa_min`): an idle session with no work for longer than the waiting threshold is worth a look, and the value can be raised in the config if the leader's answers normally take longer.

| Situation | How to detect | State |
|---|---|---|
| Waiting for an answer | `status` equal to `waiting` in the session JSON and `now − statusUpdatedAt` above `limiar_espera_min`; when `statusUpdatedAt` is missing or zero, the mtime of the session file is used | V |
| Busy but stuck | any status other than `waiting`, `idle` and `shell` (in practice `busy`) and the project's `.jsonl` transcript stalled above `limiar_travada_min`; without a transcript it ages from `statusUpdatedAt` (or the session file mtime) against the same `limiar_travada_min`, so it alarms `TRAVADA` too (F3, a measured threshold for long tool calls without transcript writes is still open); still missing: add the CPU of the pid's tree without progress and the absence of a ticket in the heavy-job queue | V (transcript), A (CPU and threshold) |
| Idle (`OCIOSA`) | `status` equal to `idle` in the session JSON and `now − statusUpdatedAt` above `limiar_ociosa_min` becomes the deviation `OCIOSA`; when `statusUpdatedAt` is missing or zero, the age comes from the mtime of the session file (EFI-2), so waiting and idle still alarm; a recent idle is a row `ociosa` with no deviation; an idle session never falls into `ocupada` or `travada`; an ordered stop (`parada/<nome>`) takes precedence | V |
| Dead | session in the `esperadas` list with no live process | V |
| Ordered stop | file `parada/<nome>` in the state directory; never a deviation | V |
| Permission prompt | blocks like a question; still to see whether it shows up as `waiting` | A |
| Account usage limit, network down | still no detector | A |
| Disk, memory, OOM | outside the watchman: the cgroup and `/bigtech:watchcode` already cover them; do not duplicate | (outside) |
| Heavy job stalled | outside the watchman: `pesado` itself cuts at the 15 min ceiling | (outside) |
| Context full | outside the watchman: autocompact covers it | (outside) |
| The session itself waiting | the `Notification` hook (matchers such as `permission_prompt` and `idle_prompt`) runs a command with no model and can alert the phone; not confirmed that `idle_prompt` fires on an AskUserQuestion (test writing to a file), and there is no "waiting for X s" event | A |
| Another session ended | the `notify_when_idle` of SendMessage alerts once when another local session goes idle or exits (no token cost to subscribe, expires in 12 h, only the main conversation subscribes); serves for "finished", not for "waiting for the leader"; still to confirm whether it is the `notify_idle` of `peerFeatures` | A |
| Running a command (`executando`) | `status` equal to `shell` means a command is running (a foreground Bash tool or the `!` mode); the CLI UI shows it as "working". The transcript stays still while the command runs, so `shell` has its own state with no `TRAVADA` alarm until the transcript has stalled above `limiar_shell_min` (default 60 min, a larger threshold than `limiar_travada_min` so a truly hung command still alerts). Without a transcript, the age comes from `statusUpdatedAt` (or the mtime of the session file); with no date at all the row stays `executando`. The threshold is finite on purpose: if `shell` turns out to mean something else (for example an idle session with a flag), a misread costs at most a late `TRAVADA` alarm, never silence. Confidence: medium (about 70% that it is command execution, about 30% on the exact trigger); the Claude Code documentation does not define the `shell` status, so this is a gap of the CLI, not of the plugin | A |
| Clock skew (`RELOGIO`) | a timestamp more than 60 s in the future (`statusUpdatedAt`, session file mtime or transcript mtime) is discarded as unknown, the next source is used, and a `RELOGIO` deviation is raised once; a future value never gives a negative age that hides an alarm | V (tests) |
| `status` values | `busy`, `shell`, `idle` and `waiting` are not documented by Claude Code (the CHANGELOG only names busy, waiting and idle); watch the file during an AskUserQuestion, a permission prompt and a foreground command. The JSON also carries `waitingFor`, which the watchman does not read yet | A |
| Leader presence | the project's autopilot flag v2, set by `/autopilot --sleep` and read by `skills/autopilot/bin/estado.py` (sleeping = valid flag, level on or yolo, `dormindo` true, 10 h window open); this skill never sets or clears it (AP-4, AP-4b); never `UserPromptSubmit`, which also fires on cron ticks | V (reader contract), A (live) |

## The 3 decision classes

| Class | Who decides | When | What the session does |
|---|---|---|---|
| 1 | the session itself | technical decision, reversible, within the scope of the order; cheap tie-break and reversible choice go here | decides, records and moves on |
| 2 | the C-level of the domain (for example `bigtech:caetano-cto` in engineering) | technical or product doubt, reversible, outside the session's scope | with the leader asleep, asks the C-level, which decides and records it for the leader's ratification; with the leader awake, asks the leader |
| 3 | the leader only | commit after the permission classifier blocked an agent; permission; rule or law; spend; irreversible action; GPU use; merge to the main branch; tag; deploy | records the question in the pending items, with the recommendation, BEFORE blocking, and switches work |

The C-level is expensive (opus): it enters only on a real technical doubt, not on every question. Presence comes from the "leader asleep" flag, never from assumption. Read the question before classifying it, and adjust the matrix from the real stops.

## Pre-flight, queue and keep going, summary on waking

- **Pre-flight:** before the leader sleeps, each session lists the decisions it foresees needing, and the leader answers all of them at once.
- **Slice that depends on the answer:** three exits, in this order. (1) Take an item with no dependency on the question, via the Pré-requisito column of `TODO.md`: another wave or group, test or doc of the part done, or the wave's cleanup. (2) If the choice is reversible, follow the recommended option left in the queue, on its own branch, with no merge, no push to main and no tag, for the leader to approve or discard in the morning; never with the irreversible (deploy, permission, deleting data, key rotation, schema, secret). (3) If nothing is left, stop for real: stopped without work spends nothing.
- **Queue and keep going:** faced with a class 3 decision, the session records the question in the project's pending items (the INBOX of `TODO.md`, if there is one), with the recommendation, and moves on to the next item that does not depend on it.
- **Single summary on waking:** all pending decisions, in a batch, each with its recommendation.

## Model-free watchman (`bin/vigia.sh`)

Session loops die with `/compact`, restart and closing; the system timer survives a dead session, a usage limit and `/clear`, and the mechanical part runs offline, with no model. The watchman does not read the journal or coredumps: crash detection belongs only to the `/bigtech:watchcode` daemon.

| Subcommand | What it does |
|---|---|
| `check [--dry-run]` | one pass: reads the session JSONs and the transcripts' mtime, applies the detectors, writes the state to `log.tsv` and acts only on a new deviation: while the project of at least one live session sleeps, when the project of the deviating session itself sleeps, it appends the deviation to `fila.md` with no `- PROJETO:` line, so `entregar --sem-projeto` (or the plain `entregar`) delivers it; otherwise, or with no live session, it alerts the phone (KDE Connect; without it, `notify-send`). A reader failure counts as awake, and a refused queue write falls back to the phone. With `--dry-run`, it only prints the state and the deviations (`NOVO` or `ja avisado`), without writing, queueing or alerting. |
| `status` | per session and in total, the availability and the minutes waiting over the last 24 h, read from `log.tsv` |
| `instalar [--intervalo MIN]` | installs and enables the systemd --user timer `bigtech-eficacia.timer`, with minimum priority (default 5 min); without `systemctl`, it fails with a clear message |
| `remover` | turns off and deletes the timer and the service |
| `entregar [--projeto <raiz>]` | delivers and archives the queue: with `--projeto`, only the items whose project root is `<raiz>` (the path is resolved to the main root first: worktrees, symlinks); with `--sem-projeto`, only the items with no root, plus `decisoes_clevel.md` and `desvios_noite.md`; without either, everything. Never touches the autopilot flag |

**Optional config** at `${XDG_CONFIG_HOME:-$HOME/.config}/bigtech/eficacia.json`. The `esperadas` key lists the session names (the `name` field of the session JSON, as `check --dry-run` shows them). Without the file, the defaults apply and no session counts as expected, and the dead-session detector stays off.

**Opt-in keys** in the same file (all off by default; a wrong type counts as off):

| Key | Type | Effect |
|---|---|---|
| `fim_de_turno` | `true` | The `Stop` hook blocks **once** when there is open work and the machine has slack. It only blocks when **all** hold: fewer than 4 live agents in `background_tasks` (`subagent` or `teammate` not in a terminal status); load below cores minus 2; more than 4 GiB of available RAM; no valid declared stop; `stop_hook_active` false; before 2026-12-25 04:59 BRT (UTC-03:00); the rule expires at that instant and never blocks after it. The block message asks the model to declare the stop: `python3 -I "<plugin>/skills/eficacia/bin/fim_turno.py" declarar <session> <lider\|pausa\|sem_trabalho>`. A declaration lasts 30 min, stored per session under `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/fim_turno/`. If one hour has passed since the last cleanup, the message also asks the model to delete its own builds and temporary files. Any error in the hook: it does not block. |
| `vigia_so_log` | `true` | `vigia.sh check` writes its notices only to `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/avisos.log`. It calls neither `notify-send` nor KDE Connect. |

The autopilot gate of `hook_fim_turno.sh` (AP-4b) runs before the `fim_de_turno` rule and is unchanged.

```json
{
  "esperadas": ["projeto-a", "projeto-b"],
  "limiar_espera_min": 10,
  "limiar_travada_min": 15,
  "limiar_ociosa_min": 10,
  "limiar_shell_min": 60
}
```

**State** in `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/`: `log.tsv`, `desvios.txt`, `fila.md` (the machine-wide queue: each question or permission item has one `- PROJETO:` line, and the deviations queued by `check` have none) and the stops in `parada/<nome>`. Autopilot decisions are not stored here: `vigia.sh registrar` appends them to the project's own decision log (see *Queue and decisions* below). The legacy `decisoes_clevel.md` is no longer written by any plugin code; `vigia.sh` still reads it if it exists. To mark an ordered stop and unmark it on resuming:

```bash
d="${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/parada"
mkdir -p "$d" && touch "$d/projeto-a"   # pause: the session does not become a deviation
rm -f "$d/projeto-a"                    # resume
```

**Current limit (A):** the timer alerts the phone, or queues the deviation while a live session's project sleeps, but does not wake the management session. The management acts when it is called and reads the state with `vigia.sh check --dry-run`.

## "Leader asleep" lock: verification status

- **Status: not yet verified live with the v2 flag.** The hooks `bin/hook_lider_dormindo.sh` (PreToolUse, AskUserQuestion), `bin/hook_permissao.sh` (PermissionRequest) and `bin/hook_fim_turno.sh` (Stop) are registered in the plugin's `hooks/hooks.json`, and each one asks `skills/autopilot/bin/estado.py` for the verdict. `tests/test_autopilot_gate.sh` covers the verdicts with a stub of the reader (`tests/stub_leitor.py`), the real reader with no flag, the reader failing, the wrapper printing nothing, and the three hooks. The earlier live proof, of 24/11/2026, ran on the mechanism that AP-4b replaced, so it says nothing about the v2 flag.
- **Queue and decisions:** a question blocked while the project sleeps goes to `<estado>/fila.md` with the project root, time, session and options (written under flock). Decision: `vigia.sh registrar "<texto>"` appends a dated line with the session name to the project's own decision log (a `decisoes*.md` file in the project's `docs/` folder or, failing that, in its root; `docs/decisoes_autopilot.md` when there is none; two candidates are refused), not to the state folder. `vigia.sh entregar --projeto <raiz>` delivers and archives the items of that root only; `vigia.sh entregar --sem-projeto` delivers the items with no root; the plain `vigia.sh entregar` delivers everything.
- **How to check live:** in a test profile (isolated `CLAUDE_CONFIG_DIR`) with the plugin installed, run `/autopilot --sleep` for a project, provoke a question there and confirm it comes back denied with the reason; then run `vigia.sh entregar --projeto <raiz>` and check that the item was delivered.
- **If the proof fails,** the gate is fail-open, so the question is not denied and the sleep is not enforced. A reminder in a prompt does not hold (last topic on this page), which is why the enforcement lives in the hooks.

## Management spend diet

- A short tick prompt that points to memory instead of repeating the rules.
- Report by exception: the management and the sessions speak only when something changes and requires action.
- One cycle, not two: do not run `--sessao` alongside the timer or another tick.
- No ListAgents or `docker ps` in routine.
- Push once per episode.
- The cadence changes only with the leader's approval.
- Lean restart of the management session: `/memo_persistente` and `/clear` belong to the leader.
- Do not discuss a plan in the most expensive session: write the plan down and implement it in a new session.
- Measure management overhead and the cost of delay, and show them to the leader. The usage % comes from them.

## Cleanup

Each session cleans its own unused builds and temporary files when it closes each wave, without being charged. The management does not charge hourly cleanup, because the hourly charge ran three times without deleting anything. This skill changes no user rule: their cleanup rule stays as it is.

## The limit: a reminder does not hold

A reminder in a prompt or in memory does not hold; the fix is mechanical and preventive. On the origin night, the order was in every tick prompt and the same lesson had been in memory for days, and none of that changed the behavior. That is why each fix in this skill is a mechanism (timer, flag, hook, pending item recorded before blocking) or a step taken before the problem (the pre-flight), never another warning.
