# DESIGN - skill `watchcode`

> Spec validado em brainstorm. Data: 2026-07-19. Porte: solo/pessoal (sem constelação bigtech). Escopo: fase única, user-space (systemd --user), Linux com systemd/journald.

> **Superado em parte desde a 2.9.0.** Onde este documento fala em tick, `ScheduleWakeup`, varredura a cada 120 s ou classificação pela sessão, vale o desenho novo: o daemon classifica, colore e grava um arquivo por sessão, e um hook entrega o achado no evento de pedido e no fim de turno. A seção "Engineering notes", no fim, veio do `SKILL.md`.

## Propósito

Enquanto agentes/main estão codando (compilando e RODANDO binários de produto), crashes reais (OOM, SIGSEGV, SIGABRT, coredump de produto) às vezes passam despercebidos. O `watchcode` é um vigia: um daemon leve varre o journal/coredumps a cada 120s procurando crashes REAIS causados pelo trabalho de codificação, e a sessão Claude reage a cada achado. Crash **desta sessão** dispara um ciclo de diagnóstico (Caetano/CTO, modelo herdado da sessao); crash de **outra sessão** ou do **sistema/apps do usuário** vira só relatório.

## Comandos

- `/bigtech:watchcode --on` - arma (scoped ao cwd), registra a sessão, sobe o daemon (ou adota um órfão).
- `/bigtech:watchcode --off` - encerra na hora: desregistra a sessão, scan final, resumo, derruba o daemon se for a última.
- `/bigtech:watchcode --status` - mostra se está armado, por quantas sessões, e achados acumulados.

## Arquitetura - daemon "burro" + leitor "inteligente" (Claude)

O trabalho mecânico (detecção) é do daemon; o julgamento (classificar + rotear) é da tick do Claude. Isso torna a **adoção de órfão** trivial: quem classifica é o leitor, contra o escopo da sessão atual.

| Peça | Responsabilidade |
|---|---|
| skill `watchcode` (`on`/`off`/`status`) | registra/desregistra a sessão; sobe/adota/derruba o daemon; arma a tick |
| daemon `systemd --user` transitório (SINGLETON) | loop 120s: detecta crash real, filtra baseline, **anexa achado cru** (`time,sig,exe,pid`) a `findings.jsonl`; persiste `last_scan` |
| tick Claude (~120s, ScheduleWakeup) | lê achados novos (cursor por sessão); **classifica** por caminho do EXE contra o `scope`; roteia |
| `baseline.txt` | padrões de EXE / regex a ignorar (usuário estende) |
| registro `sessions/<sid>` | refcount: daemon vive enquanto >= 1 sessão registrada |
| state `$XDG_RUNTIME_DIR/watchcode/` (tmpfs) | `scope`, `last_scan`, `findings.jsonl`, `cursor/<sid>`, `daemon.armed`, `sessions/` |

## Detecção (só erro REAL conta)

Duas fontes, a cada ciclo, na janela desde o último scan (default 130s de sobreposição sobre a cadência de 120s; `coredumpctl` retém dumps, então scan atrasado não perde nada):

- **coredumpctl** (`coredumpctl list --since <last> --no-legend`): SIGSEGV / SIGABRT / coredump de produto. Saída estruturada: `TIME PID SIG EXE`.
- **journal OOM** (`journalctl --since <last> | grep 'Out of memory: Killed process'`): OOM não gera coredump (SIGKILL), por isso ramo separado.

**Baseline ignorado** (`baseline.txt`, defaults):
- `/var/tmp/*_probes/*` (sondas de sanitizer que abortam de propósito)
- `*/audit/scratch/*` (binários de scratch de auditoria)
- `*death*test*` (death-tests que abortam de propósito)
- ramo journal: linhas `NVRM`, `drkonqi` e de um serviço local que responde 503

Regra: só **OOM / coredump de produto inesperado / SIGSEGV fora do baseline** vira achado.

## Classificação na leitura (3 classes por caminho do EXE)

A tick do Claude lê cada achado novo e classifica contra o `scope` (project root = cwd de quem armou/lê):

1. **`this`** - EXE sob o project root da sessão atual -> **único caso que dispara o ciclo de conserto**: delega **Caetano/CTO (modelo herdado da sessao)** que diagnostica (coredumpctl + `gdb`/backtrace, código, logs), **propõe o fix SEM aplicar**, e recomenda *simples (1 especialista) vs Cosimo montar time bigtech*.
2. **`other-session`** - EXE sob outro `.../Projects/<x>/` -> **só relatório, NÃO propor, NÃO debugar** (o trabalho é da outra sessão):
   ```
   De: WatchCode
   Para: sessão de <caminho do projeto x>

   [Relatório técnico por tipo de erro]
   ```
3. **`system`** - EXE fora de qualquer `Projects/` (apps/sistema do usuário) -> **só relatório**, pra debugar noutra sessão:
   ```
   De: WatchCode
   Para: Usuário

   [Relatório]
   ```

Só a classe **(1)** diagnostica/propõe. **(2)** e **(3)** são relato puro.

## Ciclo de vida

- **`on`**: reap de sids mortos; registra a sessão atual (com seu `scope`=cwd e um `cursor` iniciando em 0 para consumir backlog de um órfão). Se o daemon não está no ar -> sobe. Se está no ar com registro vazio (**órfão**) -> **adota** (só registra; deixa ele coletando). Se está no ar já registrado -> no-op.
- **Enquanto armado**: a tick (~120s) lê `findings.jsonl` do cursor da sessão, classifica e roteia (delega Caetano em `this`; relatório em `other`/`system`). Avança o cursor.
- **Fim do loop (Opção 1 aprovada)**: **automático** quando a thread principal fica ociosa (sem agentes de codificação pendentes por um tick) **OU** `/bigtech:watchcode --off` manual. No fim: desregistra a sessão; **scan final**; emite o **resumo** (achados classificados desta sessão + o que um órfão adotado já havia coletado; inclui erros de sistema/apps do usuário na janela ativa; ou "nada anormal"); se o registro ficou vazio -> **derruba o daemon** (sem órfão).

## Higiene

- state em `$XDG_RUNTIME_DIR/watchcode/` (tmpfs) -> limpo no boot.
- reap de sids mortos em `on`/`status` -> daemon não vira zumbi.
- daemon transitório (`systemd-run --user`) -> sem arquivo permanente; log via journald (rotação automática).
- `findings.jsonl` vive no state tmpfs -> não acumula entre boots; `off` do último derruba tudo.

## Bordas e erros

- Sem crash na janela -> `findings.jsonl` vazio -> resumo final "nada anormal".
- `coredumpctl`/journal ilegível -> daemon loga e segue (não trava); a tick reporta a degradação.
- `on` duplo na mesma sessão = no-op. `off` idempotente.
- Delegação do Caetano falha/retorna vazio -> a tick reporta o achado cru ao usuário (não engole).
- Múltiplos drivers (2 sessões armadas) -> cada uma tem cursor próprio e classifica contra seu escopo; o daemon (singleton) só alimenta dados crus.

## Fora de escopo

- Aplicar/commitar fixes automaticamente (a classe `this` só diagnostica e propõe; `other`/`system` só relatam).
- Monitorar métricas contínuas (CPU/mem) - só crashes reais.
- Cross-platform: fase única Linux/systemd. Nota no SKILL.md (macOS: `log show` + Crash Reporter; Windows: Event Log / WER) sem implementar.

## Costuras de teste (env overrides)

`WATCHCODE_STATE_DIR`, `WATCHCODE_COREDUMP_CMD` (stub de coredumpctl com fixture), `WATCHCODE_JOURNAL_CMD` (stub de journalctl), `WATCHCODE_BASELINE_FILE`, `WATCHCODE_SCOPE`, `WATCHCODE_PROJECTS_ROOT`, `WATCHCODE_ONESHOT`, `WATCHCODE_INTERVAL`. Permite testar detecção/baseline/classificação (this/other/system) sem crash real.

## Entregáveis

- `skills/watchcode/SKILL.md` - controlador (on/off/status) + como a tick lê/roteia + nota cross-platform.
- `bin/lib.sh` - funções puras: state, registro/reap, detecção (parse coredumpctl + OOM), filtro baseline, classificação, formatação de relatório.
- `bin/watchcode_daemon.sh` - loop do daemon (detecção -> findings.jsonl).
- `bin/watchcode.sh` - controlador (on/off/status; sobe/adota/derruba daemon via systemd-run).
- `tests/test_watchcode.sh` - harness shell com fixtures injetáveis.

## Engineering notes (moved from SKILL.md in 2.9.0)

### Sensors

- **coredump** (`coredumpctl`): a crash with a generated core.
- **oom** (kernel journal, `Killed process N (comm)`; `.src:"kernel"`): the kernel OOM killer.
- **oom via systemd-oomd** (`journalctl -u systemd-oomd`, `Killed /cgroup/path...`; `.src:"oomd"`): `systemd-oomd` kills on cgroup pressure BEFORE the kernel OOM killer acts, with a different format and a dedicated sensor. The `comm` is derived from the cgroup path (best effort: it recognizes the `app-<nome>.scope` / `run-<nome>.service` pattern; outside that pattern, it uses the last segment of the path as is).
- **vram** (kernel journal, `journalctl -k`): a GPU failure attributable to an app, not generic driver noise. NVIDIA: `NV_ERR_NO_MEMORY` (VRAM exhausted) and Xid 13/31/43/69 (app/MMU failure; other Xid codes are driver noise and do not trigger a finding). AMD: `amdgpu...GPU reset`, `ring ... timeout`, `VM_L2_PROTECTION_FAULT`. **Measured against 30 days of real journal from the machine where the sensor was developed: 83/83 `NV_ERR_NO_MEMORY` events captured.** **Known limitation (declared, not fixed)**: the Xid parser only recognizes the format `NVRM: Xid (PCI:bus:dev.func): NN, ...` (the Xid number after the `)`, so it is not confused with the digits of the PCI address inside the parentheses); an Xid reported without those parentheses (for example `NVRM: Xid: 13, ...`) would go unnoticed. In those 30 days of journal the alternative format never appeared (0 `NVRM: Xid` lines without parentheses; the 83 real events are all `NV_ERR_NO_MEMORY`), and widening the regex would only add false-positive surface for a format never observed; so the limitation stays documented here instead of being "fixed" blindly.
- **disk** (kernel journal, `journalctl -k`): `No space left on device`, btrfs ENOSPC/csum, `Buffer I/O error`, `EXT4-fs error`, remount read-only. **Known limitation**: the most common case of a full disk breaking a build, where `ld` dies with `No space left on device`, appears on the linker's own **stderr** and does not reach the kernel log; this sensor does not cover that case, only what the kernel reports (direct-write ENOSPC, btrfs corruption, block error). Do not claim coverage it does not have.
- **pids** (user cgroup, `/sys/fs/cgroup/user.slice/user-<uid>.slice/pids.current` against the `ulimit -u` ceiling): the PREVENTIVE process-exhaustion sensor, the ONLY one that is not from the journal. It measures the user's task occupancy (processes + threads) every cycle and emits a finding when crossing fixed steps: warn at 60% of the limit, crit at 80%, re-arming with hysteresis (warn re-arms below 55%, crit below 75%); a step already announced is not re-announced every cycle. The measuring and recording path is 100% bash builtin (zero fork): in the incident of 01/09/2026 the daemon itself failed to fork 680 times, so the alert must go out without creating any process. The finding carries only numbers (`cur`, `max`, `level`); the sensor does not identify who consumes the processes (identifying would require scanning /proc, which forks). If the source disappears mid-flight, it emits a single `level:"err"` finding and marks the state (`pids_sensor`); it never pretends green. **Transport redesign (01/09/2026)**: the other five sensors no longer run in a cycle that forks every 120s; they read a SINGLE continuous stream (`journalctl -f`, see the next section), so processing one line costs 0 forks and pids no longer needs to "skip" the other sensors to save processes (an old limitation, removed; see Guards). **Known limitations**: (1) `pids.current` of the user slice is a FLOOR of the count that RLIMIT_NPROC sees: processes of the same UID outside `user.slice` (a system service running as the user) count toward the limit but not toward the sensor, so the alert can arrive late, never early; (2) on a host without cgroup v2 or without the slice file, the sensor is born inactive and `pids_sensor` in the state folder says `disabled`; (3) deliberate fail-closed: if the pids measuring source disappears while the daemon was in the crit step, pids does not release the ONLY action that still forks in the new regime (reopening the journal stream after it dies), just because it stopped measuring; without knowing how much headroom exists, it assumes scarcity and keeps the restart postponed until the source responds again (see Guards).

### Transport: continuous journal stream (redesign 01/09/2026)

The daemon no longer wakes every 120s to rerun `journalctl`/`coredumpctl` from scratch (the old design cost **69 processes per idle cycle, ~2,070/h measured**, just to discover that nothing was new). It keeps ONE long-lived child process (`journalctl -f -o json`, the same 5 fields as always) and reads from that stream with `read -t` (builtin); each line is a journal entry, already with the resume cursor embedded (`__CURSOR`). Routing, field extraction and finding recording are 100% bash builtins (regex/`case`/`printf`): **cost measured with `strace -f -c`: 0 processes created per unmatched line and 0 processes created per recorded finding**, at any volume (100 lines of pure noise or 50 real findings cost exactly the same ~10 STARTUP processes, no more). The five detection patterns (Xid, amdgpu, ENOSPC, `Killed process`, the oomd cgroup) migrated intact; coredump is now read from the SAME stream (`systemd-coredump` writes to the journal the fields the finding uses (ts/sig/exe), so nothing is lost compared with `coredumpctl`).

**Resume without loss or duplicates**: each line read updates the cursor in memory; the cursor is persisted to disk (`stream_cursor`) on every line processed, which covers "on every finding". If the stream dies (journal rotated, process crashed), the daemon reopens with `--after-cursor=<cursor>`; the journal delivers only what comes AFTER, without reprocessing what was already read. This removes by construction the defect the old transport had (a time window rescanned from scratch on every cycle, re-announcing the same items while others never appeared; measured: 20 new items, only 14 appeared, the 15th never arrived).

**Forms that `journalctl -o json` sometimes emits** (documented in the man page, handled explicitly, never silently): a field larger than 4096 bytes becomes `null` (the line simply lacks that field: treated as absent, with no false finding and no breakage of the loop); a non-UTF-8 or repeated field in the same entry becomes an ARRAY instead of a string; that case is NEVER discarded: it becomes a visible finding, marked as unreadable text (for example a coredump with `COREDUMP_EXE` as an array remains a coredump finding, with ts/sig readable and the `exe` marked; a generic kernel line whose `MESSAGE` arrives as an array becomes `kind:"unparseable"`, since none of the 5 parsers knows which sensor it would belong to).

### Exhaustion guards (D0)

- **rotation guard**: the daemon loop measures the elapsed time of each lap with `$EPOCHSECONDS` (builtin, no fork) and, if 3 consecutive laps/restarts finish in less than half the requested interval, the daemon ends itself and writes the reason to `spin_guard`; stopping watch is an accepted cost, while spinning without sleeping is not. It covers the scenario measured in the 01/09/2026 incident (builtin read from the sleep fifo failing without trying to fork, instant return, loop spinning free) AND the new stream transport scenario (a stream that dies and does not come back, or a restart storm: systemd/systemd#36247, journalctl crashing under fast journal rotation). **Known limitation**: under TOTAL process exhaustion, when the external `sleep` fallback (used if the fifo is unavailable) also fails to fork, the guard never gets to run. It was measured and repeatedly confirmed that bash, under persistent `fork()` failure for an external command, terminates the script itself after a few attempts with backoff (it does not spin free; it simply never reaches the guard, because the process already ended); this specific sub-scenario is covered by bash's own behavior, not by the guard.
- **postponed stream reopening under crit, detection not blinded**: in the old design, the pids crit step skipped all 5 sensors (it existed so as not to spend 69+ forks per cycle under scarcity). In the stream transport, processing one line costs 0 forks, so skipping sensors saves nothing anymore, and it would only blind the watch exactly when the machine is in its worst state. **What survives, in another form**: the ONLY action that still forks in the steady regime is reopening the stream after it dies (journalctl crashed, journal rotated). If that happens while pids is in crit, the daemon does not reopen: it postpones until the step disarms (hysteresis re-arm, like the rest of the sensor), and only then reopens from the cursor. The gap is covered by the persistent journal; nothing is lost, only delayed. Detecting coredump/OOM/vram/disk while the stream is already open CONTINUES normally during crit: the old limitation ("crit blinds the 5 sensors until the next cycle") is no longer true.
- **cursor rejected / journal vacuumed**: if journalctl refuses `--after-cursor` (cursor pointing to an entry already vacuumed from the journal), the SECOND quick restart in a row discards the cursor and uses `--since=@<timestamp of the last line read>`; this covers the case, at the declared cost of possible duplicates re-announced in that specific window (better than stalling without resuming).
- **exit cleanup under persistent exhaustion**: the daemon's exit trap closes the stream (kill+wait, builtins) and removes `daemon.armed`/`sleep.fifo` with `rm`, which requires a fork (bash has no builtin for removing files). **Accepted limitation**: under persistent process exhaustion this cleanup may not complete. The residue is harmless: the next startup reuses the fifo that already exists (`wc_daemon_sleep_init` only calls `mkfifo` if `[ -p "$fifo" ]` is false), and the `daemon.armed` flag is overwritten (`: > "$FLAG"`) at the next startup, so no leftover state prevents the daemon from working again.
- **daemon crash (not stream crash)**: as the cursor is persisted to disk on every line processed, a crash of the daemon PROCESS (not only of the stream child) loses at most the window between the last line processed and the crash; the next startup resumes from there; there is no event loss (the journal is persistent), only a possible re-announcement of the lost window.
- **orphaned stream process if the daemon dies abruptly**: the transport keeps one long-lived child (`journalctl -f`, or `$WATCHCODE_STREAM_CMD` in tests) for the whole life of the daemon; its orderly shutdown (`wc_stream_close`, kill+wait) runs only through the exit `trap`, and an uncatchable signal (SIGKILL) fires no trap at all. **Measured**: killing the daemon with signal 9 in an isolated scope, the child survived, reparented. The real guarantee does not come from the trap; it comes from `bin/watchcode.sh` starting the daemon with `systemd-run --user --unit=watchcode-daemon --collect`: the standard shutdown mode of a systemd unit kills the WHOLE CGROUP (daemon + child) even when the trap does not run. **Declared consequence**: whoever starts `watchcode_daemon.sh` OUTSIDE that unit (running the script directly, without `systemd-run`) loses this guarantee; a SIGKILL in that case leaves `journalctl -f` (or the test's `$WATCHCODE_STREAM_CMD`) orphaned, reparented, running indefinitely with nobody to close it.

### Baseline

It ignores known noise via the LOCAL baseline `~/.config/bigtech/watchcode_baseline.txt` (not versioned; without it, the generic example `${CLAUDE_SKILL_DIR}/baseline.txt`). Extend the local baseline for new false positives: every new finding (coredump/oom/oomd/vram/disk) passes through the baseline before becoming a finding (against the `exe`/`comm` when it exists, otherwise against the raw journal line). **Note on the stream transport**: the comparison is made against the JSON-escaped form that journalctl emitted (never unescaped); real paths/comms contain no `"`, `\` or control characters, so the existing baseline patterns keep their behavior; if that ever changes, the baseline pattern must be written against the escaped form too.

### Cross-platform note (not implemented)

Linux/systemd/coredumpctl. Future ports: macOS (`log show` + DiagnosticReports); Windows (Event Log / WER).
