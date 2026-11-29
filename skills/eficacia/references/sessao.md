# --sessao mode: in-session agent monitor

Agent monitor. Origin requirements, in the text of the skill author's request (not of this session's user), condensed into the procedure below:

> crie um MONITOR com as seguintes caracteristicas:
> 1-ticks a cada 5 minutos
> 1.1- se modo autonomo ligado
> 1.1.1-se main e os agentes estiverem sem fazer nada, descubra o motivo e resolva. Depois mande que continuem trabalhando no projeto;
> 1.2- se modo autonomo desligado
> 1.2.1-se o trabalho que estavam fazendo acabou, escreva na tela que o trabalho foi concluido
> 1.2.2-se o trabalho que estavam fazendo ainda nao acabou descubra o motivo, resolva e mande retornarem ao trabalho
> 2- prazo 7 dias

and then: "crie uma skill chamada olhe_agentes que ligue sempre esse monitor" (merged into eficacia, --sessao mode, on 29/11/2026).

## State (per project)

`SLUG` = name of the cwd folder (for example `meu-projeto`). State directory: `~/.config/olhe_agentes/$SLUG/`.

The directory keeps the old name (olhe_agentes) so that the deadline and the leader's stop already recorded are not lost.

- `prazo`: epoch of the end (start + 7 days).
- `parada_do_lider`: exists while there is an ORDERED STOP by the user. The main writes the file when the user orders the stop and deletes it when they say to continue. Line 1 is the date; the rest is what stopped and why.
- `concluido_avisado`: identifier of the last work already announced as done, to avoid repeating the notice.

## Optional dependencies

The monitor works without either one. Each is optional and only counts if it exists in the user's configuration; without it, the indicated behavior applies.
- **Autonomous mode file** `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/$SLUG.json`: present and within the deadline, it turns autonomous mode on, and what the monitor may resolve on its own is the scope this file records. Without it, autonomous mode counts as OFF and step 6 of `--sessao --tick` applies.
- **Session snapshot** (`project_session_atual.md` in the project memory): says what the work in progress is. Without it, the work in progress is the user's last request in this conversation, checked with `git status` and `git log -3`. If that is not enough to say the work is over, the monitor does not announce completion: it shows what it saw and asks.

## `--sessao` (turn on, default of the mode)
1. `mkdir -p ~/.config/olhe_agentes/$SLUG`.
2. If `prazo` does not exist or has already expired, write `$(( $(date +%s) + 7*86400 ))`.
3. If the timer `bigtech-eficacia.timer` is active (`systemctl --user is-active --quiet bigtech-eficacia.timer`), do NOT arm the cycle: the timer's watchman already covers the sessions. Tell the user and suggest `/bigtech:eficacia --gerente`. Without the timer, arm the cycle: `ScheduleWakeup` with `delaySeconds: 300` and `prompt: "/bigtech:eficacia --sessao --tick"`.
4. Answer the user in one line: monitor on, the time of the next tick, the deadline, and whether a user stop is active.
**Limit that must be declared:** the monitor lives INSIDE the session. If the window closes or Claude crashes, the ticks stop with it. Nothing from outside safely resumes the session. To survive a restart, offer the user the local twin: the system's local scheduler or `/schedule`; the choice is theirs.

## `--sessao --off`
`ScheduleWakeup` with `stop: true`, then one line confirming it. The state files stay.

## `--sessao --status`
Shows the remaining deadline, the user's stop (yes or no, and its text), autonomous mode, the agents in flight and the work commands running.

## `--sessao --tick` (the cycle, every 5 minutes)
1. **Deadline:** if expired, write "monitor de agentes encerrado (prazo de 7 dias)" and do NOT reschedule. End.
2. **State reading**, always by command and never from memory:
   - autonomous mode: file `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/$SLUG.json` present and within the deadline (optional; without it, OFF);
   - agents dispatched by this session that still have no final report, with the mtime of each `.output`. It lives in Claude Code's temporary directory: the base is `$CLAUDE_CODE_TMPDIR` when set and, without it, the system temporary directory (`$TMPDIR` or `/tmp` on Linux, `/tmp` on macOS), followed by `claude-$UID/`; inside it the observed path is `<slug-do-cwd>/<sid>/tasks/*.output`, so check with `ls` before measuring. **The `.output` is a SYMBOLIC LINK: measure with `stat -L -c %Y`, never `stat -c %Y`, which reads the link's creation date and falsely reports silence (measured on 03/10/2026: 881 s without `-L` against 2 s with `-L`, with the agent writing);**
   - work commands running, in a SINGLE `ps`/`pgrep` call (never one process per item): ctest, cmake, ninja, cc1plus, clang-tidy, cppcheck, preci.sh, docker build/run/exec, wine, cl.exe, link.exe;
   - `git status` and `git log -3`;
   - the session snapshot (`project_session_atual.md` in the project memory), to know the work in progress (optional; without it, the user's last request in this conversation).
3. **STOPPED** means silent for 5 min or more **AND** with no command running. An agent silent in the middle of a long build or test is WORKING and gets no order.
4. **The user's stop beats everything.** If `parada_do_lider` exists, the monitor only watches and reports, in one short line. It resumes nothing. When the user says to continue, the main deletes the file.
5. **Autonomous mode ON**, with the main and all the agents stopped:
   - find the reason (a report left without reply, an agent that said "aguardando", a red gate, a failed build);
   - find the cause; resolve only within the scope that autonomous mode authorizes, delegating to a specialist agent when it is product work, and record each decision;
   - resume the project's work from the snapshot or, without it, from the user's last request in this conversation.
   An agent stopped in flight first gets the simplest test (one word, asking for its state); only if it stays stopped does it get `SendMessage` with the resumption: "siga, relate em 3 linhas o que já tem".
6. **Autonomous mode OFF:**
   - the work in progress is over (everything committed and reported, no agent in flight and, if there is a snapshot, nothing pending in it): write "trabalho concluído: <o quê>", once per job (`concluido_avisado`);
   - not over and stopped WITHOUT a user order: find the reason, present the cause and the options, and resume the work only after their choice.
7. Nothing to do: one short line ("tick hh:mm, tudo em ordem" or "tick hh:mm, parada do líder ativa").
8. Reschedule within the session while it lives: `ScheduleWakeup` 300 s with `prompt: "/bigtech:eficacia --sessao --tick"`; death by restart is declared in the limit of `--sessao`.

Never do, in any branch:
- push, merge, tag or any irreversible action without the authorization the project requires;
- `SendMessage` "siga" to an agent that is working;
- resume a stop ordered by the user.

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.
