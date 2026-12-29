---
name: manter_ligado
description: 'Use when user says "manter ligado", "vou pôr o laptop na mochila", "não deixa suspender com a tampa fechada", "salva a sessão se a bateria acabar", or invokes /bigtech:manter_ligado --on, --off, --status or --limpar (old form on, off, status and limpar also works). Keeps data connection alive with lid closed (laptop in backpack, tethering) and saves state of every session when battery reaches ≤5%, without shutting machine down. Linux with systemd --user only (systemd-run and systemd-inhibit); other OS fails with clear message. Outputs in pt-br.'
argument-hint: "[--on|--off|--status|--limpar]"
---

# manter_ligado

Controller skill. Runs the script according to the argument (default `--status`). The old form without the dash (`on`, `off`, `status`, `limpar`) is also accepted, with the same effect.

- `--on` → `bash ${CLAUDE_SKILL_DIR}/bin/manter_ligado.sh on`
- `--off` → `bash ${CLAUDE_SKILL_DIR}/bin/manter_ligado.sh off`
- `--status` → `bash ${CLAUDE_SKILL_DIR}/bin/manter_ligado.sh status`
- `--limpar` → `bash ${CLAUDE_SKILL_DIR}/bin/manter_ligado.sh limpar`

When invoked, run the matching command with the Bash tool and report the output to the user.
If `--on` prints `NÃO ARMOU: <motivo>` (exit 1), tell the user it is off and give the reason, never say it is armed.
Do not ask for confirmation for `--on`, `--off` or `--status`. For `--limpar` (deletes snapshots), ask for confirmation first.

## What it does

- `--on`: registers the current session and starts a singleton guardian (a transient `systemd --user` unit) that holds a `sleep:handle-lid-switch` inhibitor (a closed lid does not suspend; the screen turns off and on through KDE) and runs a battery loop.
- At **20%**: push alert to the phone (KDE Connect; fallback notify-send). The text suggests running `/memo` on the sessions through `/rc`. `/rc` is the Remote Control of Claude Code itself; `/memo` does not come with the plugin, is optional, and exists only if it is in the user's configuration. Without it, the alert is only a battery warning.
- At **≤5%**: saves the state of **all** registered sessions (copy of the transcript, retention = 1). **It does not shut down or hibernate**: the machine keeps running.
- With `MEMO_HEADLESS=1` (off by default), at **≤5%** it also runs `claude -p` with the `/memo_persistente` skill to distill memories from each session. That skill does not come with the plugin: it is optional and only works if it exists in the user's configuration. The code does not fail without it (the output and the error of `claude -p` are discarded), but each call can take up to 90 s and delays the copy of the following sessions. Without the skill, leave `MEMO_HEADLESS` off.
- `--off`: unregisters; the guardian goes down only with the last `--off`. `--status`: shows whether it is armed. `--limpar`: cleanup.

Details: see `DESIGN.md` and `PLAN.md` in this folder.

## Platform

Linux with systemd --user only (`systemd-run` and `systemd-inhibit`). The guard `ml_require_linux_systemd` (in `bin/lib.sh`) exits with code 3 and a clear message elsewhere. This file is only the controller; there is no install path for another OS.

The battery and the power supply are read from `/sys/class/power_supply/BAT1/capacity` and `/sys/class/power_supply/ACAD/online`, the names of the machine where the skill was developed. On a machine with other names (for example `BAT0` or `AC`; check with `ls /sys/class/power_supply/`), `--on` and an armed `--status` print `aviso: bateria ilegivel`: pass it on to the user. The script does not warn about an unreadable mains source, which counts as not on mains power.

## Cross-platform note (not implemented)

This version is Linux / systemd / KDE. Twins to port in the future:
- macOS: `caffeinate -disu` in place of the inhibitor; `pmset -g batt` for the battery.
- Windows: `powercfg` / `presentationsettings` for the inhibitor; `WMICBattery` / `Get-CimInstance Win32_Battery`.

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.
