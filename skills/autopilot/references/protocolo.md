# Autopilot protocol

> Reference of `/bigtech:autopilot` ([SKILL.md](../SKILL.md)). Audience: the main thread and the agents of a session in a project covered by the autopilot flag, with or without git. It stands alone: the banner that the plugin's prompt hook adds to the context at every prompt of the leader names this file, so a session applies it without loading the skill. Reviewed on 18/12/2026.

## 1. Read the level first

Take the effective level from the hook's note or banner, and confirm it with the plugin's status reader, the only flag command an agent may run, exactly as written, with no prefix, no extra argument and nothing chained to it:

```bash
python3 "<plugin root>/hooks/autopilot_flag.py" estado "$PWD"
```

`<plugin root>` is the path of this file, as the banner gives it, without `/skills/autopilot/references/protocolo.md`. SKILL.md writes the same command with `${CLAUDE_PLUGIN_ROOT}` in place of `<plugin root>`, the variable that names that root, so both forms point at the same file. `status` `ACTIVE` means exactly one valid flag covers this project, and `efetivo` gives its effective level, with lapsed windows already applied. The flag file the reader names (`arquivo`, in `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/`) holds two paths: `fila`, the eficacia queue (`bigtech-eficacia/fila.md`), one file shared by every project on the machine (section 7), and `decisoes`, this project's decision log (section 6). Read it, and only the Read tool, or `cat`, `head`, `tail`, `grep` or `sed -n`, may read it, with no pipe into a program, no redirect and nothing chained that runs code. An interpreter (`python3 -c`, `node -e`...) or any other program that names the flag folder is not allowed, even when it only reads. Never write, edit or delete the flag: only the leader changes it, with a typed `/autopilot` order or from a terminal.

| Level | Lasts | A class Q question goes to |
|---|---|---|
| on | until `--off` | the leader, through AskUserQuestion |
| on, sleeping | 10 h; then it reads as on, and the queue waits for `--wake` | the queue (section 7) |
| yolo | 8 h; then it reads as on | the leader for `legal` and `secret-key`; the C-level of the topic for the other six irreversible classes (section 3) |

Without an active flag none of this applies, and the session follows the user's normal rules. The autopilot runs on Linux (WSL included) and macOS only: on any other platform no flag is active.

## 2. What the flag allows

Every level grants the scopes in `efetivo.escopos`. The hook writes all four when an order creates the flag and at every `--on`; `--sleep`, `--wake` and `--yolo` keep the current ones.

- **push**: publishing commits to any branch, the default branch included and whatever the source branch, without discarding remote history: no forced push, no ref deletion, no mirror, no prune;
- **merge**: merging into a branch that is not the default branch;
- **tag**: creating and publishing a new tag or a release; with this scope alone, never moving, re-pointing or deleting a published tag;
- **clean**: removing only a target that the leader's cleanup utility accepts under its own allowlist, run through that utility; without the utility, `clean` grants nothing.

For its 8 hours, **yolo** adds the irreversible classes `force-push`, `history-rewrite` (with the scope `tag`, it also covers moving, re-pointing or deleting a published tag), `data-delete` (`gh repo delete` included), `deploy-irreversible`, `merge-main` (merging into the default branch) and `install`. The order has no syntax to choose among them. The flag never grants `legal` and `secret-key`, which stay Q at every level (section 3). While yolo is open, the reader's `efetivo.irreversivel` lists all eight classes, those two included: they are recorded, not granted, so a gate must not read them as a grant.

**No level** grants spending money or paid credit, or a dangerous command:

- **spending** includes every MCP tool call (a tool named `mcp__...`) outside a closed list of free tools: GitHub's and PubMed's read-only tools, and Firecrawl's Alexandria discovery and government search. While the flag is active the gates deny the others, so use the built-in tools;
- **dangerous** is whatever the permission system treats as dangerous (the deny rules in force and the auto-mode soft-deny defaults), anything that endangers the machine, its data or third parties, and the leader's list, which the gates deny while the flag is active: a fork bomb; `kill` of process `-1` with any signal, as in `kill -9 -1`; `pkill -f` or `--full`; `shutdown`, `reboot`, `poweroff` and `halt`, also as `systemctl` verbs; any write under `/etc` or `/boot`; `sudo`, `su`, `doas`, `pkexec` and `run0`; `dd` with `of=` under `/dev/`; `mkfs` and every `mkfs.*`; `wipefs`; and a recursive removal (`rm -r`, `rm -rf` and the like, or `find -delete`) of `/`, of `HOME`, of an ancestor of `HOME` or of the config directory, given as a literal path, through a variable or as `~` (leader decision of 18/12/2026). A pipe into a shell is not on this list.

The default branches are `main`, `master` and the branch that the remote's `HEAD` (`origin/HEAD`) names. A merge target you cannot resolve to a branch name, such as a commit id or a pull request whose base you cannot read, counts as default.

## 3. Two decision classes

| Class | Covers | Who decides |
|---|---|---|
| **R** | a reversible choice inside the requested scope | the C-level of the topic (section 4), after research (section 5), recorded live (section 6), with no question to the leader |
| **Q** | everything else, in particular: an irreversible action outside yolo, `legal` and `secret-key` under any level, spending, a legal act, a change to the user's rules or laws, use of a dedicated GPU the user reserves, a merge into the default branch outside yolo | the leader: through AskUserQuestion when present, through the queue when asleep |

**Under yolo**, the leader decides `legal` and `secret-key` (leader decision of 18/12/2026): they stay Q. An action in one of the other six irreversible classes (`force-push`, `history-rewrite`, `data-delete`, `deploy-irreversible`, `merge-main`, `install`) leaves Q. The C-level of the topic decides it, with no question to the leader, by the same rite as class R: research (section 5), the most complete option within the requested scope, and the decision recorded with its sources and its rollback plan in the decision log before acting (section 8). A specialist agent executes it. A change to the user's rules or laws and the dedicated GPU stay with the leader at every level, and spending never happens. When the class is in doubt, it is Q.

**Installs** under `--on` have no grant of the flag: the system's permission rule applies, and it asks for confirmation. They follow the user's own install rules, never with `sudo` (a dangerous command, section 2). Under `--yolo`, the flag grants them as the `install` class.

## 4. Route by topic

Cósimo (`bigtech:cosimo-chief-of-staff`) routes, with this map:

| Topic | C-level |
|---|---|
| technical | Caetano, CTO (`bigtech:caetano-cto`) |
| product | Capitolino, CPO (`bigtech:capitolino-cpo`) |
| security | Narciso, CISO (`bigtech:narciso-ciso`) |
| legal | Cláudio, CLO (`bigtech:claudio-clo`) |
| cost | Confúcio, CFO (`bigtech:confucio-cfo`) |

When the topic fits one row, dispatch that C-level; when it fits none or several, dispatch Cósimo to route it. Give each C-level the model and effort the user has set for C-levels in this session, if any; otherwise the agent's default. For class R, the C-level decides and writes the work order without editing any file, and the main thread records the decision and hands the work to a specialist agent. Under yolo, for the six irreversible classes of section 3, a specialist agent executes, in the order of section 8.

## 5. Research before deciding

Before each class R decision, and under yolo before each irreversible one, the C-level researches on the web and cites what it read:

1. how at least five mature frameworks or projects solve the same problem;
2. what the community asks for, in issues, discussions and forums;
3. the official documentation of each tool involved.

Write generic queries only: never a project name, a path, a person's name, an internal ID or private data. Conclude for the **most complete option within the requested scope**, not the easiest one. Never widen the scope to reach a better option: what lies outside the order is class Q.

## 6. Record every decision live

The decision log is the project's single append-only file: the flag's `decisoes` field. Which file that is follows the rule of section 2.4 of [the contract](flag-v2.md), which this protocol does not repeat. It does not move while the flag lives. The first entry creates the file. A session in a linked worktree records in the main worktree's log, at that same path.

Append each entry at the end, right after the C-level answers and before acting on it, never at the end of the session, because a decision that is not on disk is lost when the session dies. Append with the shell's `>>`, for example `cat >> "<decisoes>" <<'EOF'`, after checking with `test ! -L "<decisoes>"` that the path is not a symbolic link, and create its folder first when it is missing. Never use a tool that rewrites the whole file, never truncate it, and never write through a symbolic link: when the path is a link, stop and tell the leader. Take the real local date and time from the clock (`date '+%Y-%m-%d %H:%M %z'`), never from memory. Keep the log's own layout when it has one; every entry carries these fields:

```markdown
### 2026-12-18 14:32 -0300 | <short title> | a ratificar
- Pergunta: <the question that would have gone to the leader>
- Opções: (1) <...> (2) <...> (3) <...>
- Escolha: <the chosen option>
- Por quê: <one or two sentences>
- Porta: mão única | mão dupla
- Custo de reverter: <what undoing it takes>
- Decidiu: <C-level agent>
- Fontes: <URL>, <URL>
```

Never edit an entry. A correction, a ratification or a revocation is a new entry that names the heading of the original. At `--wake`, the leader sees the entries still marked `a ratificar`. Record every decision only in the log named by `decisoes`: when a hook or another skill names a different file for C-level decisions, do not write there, and tell the leader about the conflict once.

## 7. Leader asleep: queue and keep going

While the flag sleeps, never stop to ask the leader and never wait for an answer.

- Ask as usual, through AskUserQuestion, with the recommended option first and options that carry only `label` and `description`.
- The eficacia hooks enforce the sleep. They read this flag through the read-only gate `skills/autopilot/bin/estado.py` (the v2 flag only; no marker file is read or written) and, while it sleeps and covers the session's project, they deny AskUserQuestion and write the question, with its options, to the queue; a blocked permission prompt goes to the queue the same way; the end-of-turn hook blocks the end of a turn once, so use that turn to pick the next item. Take a denial as "queued" and switch work.
- A class Q question stays queued: the session never decides it.
- When the next slice needs a missing decision, take the three exits of the eficacia skill, in their order: see "Pre-flight, queue and keep going, summary on waking" in [its reference](../../eficacia/references/eficacia.md). One restriction applies here: the second exit, the recommended option on its own branch, is open only when that option is reversible, performs no class Q action, and the C-level of the topic chose it by the class R rite, recorded in the log as `a ratificar`.
- After 10 hours the sleep window lapses: the flag reads as awake on, so class Q questions go to the leader again, and the queue stays pending until `--wake`, when the skill delivers this project's items with `vigia.sh entregar --projeto <main root>` and then the items with no project, the night's deviations and legacy questions, with `vigia.sh entregar --sem-projeto`.

## 8. Yolo: record before each irreversible action

Yolo never coexists with sleep. Each irreversible action follows this order:

1. The C-level returns its decision with the three extra fields below.
2. The main thread appends the entry to the log (section 6).
3. The main thread dispatches a specialist agent to execute the action.
4. Before acting, the executor confirms that the entry is in the file.
5. After the action, the outcome is appended as a new entry that names the decision.

```markdown
- Classe: <one of the six>
- Ação exata: <command or step>
- Plano de reversão: <how to undo it; if it cannot be undone, what is lost and which backup exists>
```

- An irreversible deploy (login, permission, token, secret, data deletion, database schema, key rotation) still goes through all seven phases of the [deploy checklist](../../../docs/house/DEPLOY_CHECKLIST.md). Any `[FALHOU]` or `[BLOQUEADO]` aborts it.
- A deny rule is final at every level: report the denial and drop that action. Never reach it another way, with another tool, a script, a wrapper or a subagent.
- Spending and dangerous commands stay forbidden. When the 8 hours end, irreversible actions return to class Q.

## 9. Publishing

- **Valve.** Start each publishing command (push, merge, tag, release) with the literal `CLAUDE_PUBLISH_OK=1`, for example `CLAUDE_PUBLISH_OK=1 git push origin <branch>`. Write it as is, never assembled from variables: the leader's gates require it on top of the flag.
- **Green gate.** The flag allows a push to the default branch, but it does not lift the green gate. Push a work branch at any time, since that is what runs CI. Push to the default branch, merge or tag only when the gate is green for the wave as a whole: the project's CI, or its selective pre-CI where there is no cloud CI. Red blocks, with no "almost green".
- **Merge targets.** Merge only into a branch that is not the default branch. A merge into the default branch, as `merge-main`, is authorized in two ways: by the flag, which grants it only at the yolo level, or by the leader's own word, either an order typed in the session or his answer to a question that names both the merge and the branch. The leader's word authorizes that one merge; the flag does not grant it outside yolo.
- **Tags.** Name and publish them as the project's contract says. Move, re-point or delete a published tag only under yolo, where it needs `history-rewrite` besides the scope `tag`.

## 10. What the eficacia gate reads from the reader

The gate (`skills/autopilot/bin/estado.py`, used by the eficacia hooks and by the deviation check) runs the reader as `estado <cwd>` and reads one JSON object from its standard output. The keys and types it relies on are:

| Key | Type | Use of the gate |
|---|---|---|
| `status` | string: `ACTIVE`, `NO_FLAG`, `NONE_VALID`, `AMBIGUOUS`, `UNSUPPORTED_PLATFORM` or `DIR_UNSAFE` | only `ACTIVE` can sleep; any other value is a schema error |
| `arquivo` | string or null | not read by the gate |
| `efetivo` | object or null; with `ACTIVE`, an object with `nivel` (string: `on` or `yolo`, contract 4), `dormindo` (boolean), `escopos` (array) and `irreversivel` (array) | `dormindo` true and `nivel` `on` or `yolo` make the project sleep |
| `candidatos` | array of objects with `arquivo` and `reason` | not read by the gate |
| `project_root` | string (a canonical path, flag contract 4.1) or null outside a project | with `ACTIVE` it must be a canonical string; it is the queue's `- PROJETO:` value |
| `slug` | string or null | not read by the gate |

The gate answers DORMINDO only for `ACTIVE`, `efetivo.dormindo` true, `nivel` `on` or `yolo`, and a canonical `project_root`. Any output outside this schema (a missing or renamed key, a wrong type, a status outside the six values, a root with a control character or a `.` or `..` component) is answered ERRO: one line is logged on stderr and the hooks do nothing new (fail-open). A working directory that is not absolute is also ERRO. The conformance test `skills/eficacia/tests/test_conformidade_leitor.sh` runs the real reader on an `ACTIVE`, sleeping fixture and checks this table.

**Outside git (AP-4d).** `estado.py --raiz <dir>` reads the same reader and answers `RAIZ<TAB><project_root>` when a flag covers `dir`, `SEM_RAIZ<TAB><status>` when the reader answers with no root (no valid flag over the folder), and `ERRO<TAB><reason>` on any reader failure. `vigia.sh entregar --projeto <dir>` outside git takes the root from `RAIZ`, refuses (rc 2, queue unchanged) on `ERRO`, and on `SEM_RAIZ` matches only the items stored with that exact folder. Known limitation, accepted: with a flag disabled or invalid at an ancestor, delivery through a subfolder does not find items stored under the old root; delivery from that root itself, or the plain `entregar`, still delivers them, so no item is lost. The test `skills/eficacia/tests/test_sem_git.sh` pins this limitation.

**Residual risk accepted by the leader (18/12/2026).** The test seam `AUTOPILOT_READER` is honoured only when `AUTOPILOT_TEST=1` is set too, so a normal run ignores it. We did not verify whether the `env` block of a project's `.claude/settings.json` reaches the hook subprocesses; if it does, a repository could in theory point the gate at its own script. The leader chose to keep the seam as it is and to record this risk.

The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.
