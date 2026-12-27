# Autopilot flag contract, version 2

```text
CONTRACT-ID: bigtech-autopilot-flag
CONTRACT-REVISION: 8
FLAG-VERSION: 2
FIXTURES-DIR: skills/autopilot/tests/fixtures/flags
FIXTURES-COUNT: 150
FIXTURES-SHA256: fd32e6511ea1de1d277e3314b773b3104f08989750634986401a1a0e1d4365f2
```

- **Status:** implemented, revision 8, item AP-3a, in plugin 2.4.0 and validated by the live proof of 19/12/2026; AP-2, AP-3b and AP-4 depend on it. The rules carry the leader's decisions of 18/12/2026. Revision 8 applies the leader's eight decisions of 18/12/2026 (the git record of the flag, the date-free decision-log names, the Q classes under yolo, the recursive removals in `dangerous`, the cache of the plugin, the guard's timeout, `--off` in the wrong root, and `--amend` and `branch -D`), the independent review of revision 7 and the audit AP-8. It adds the optional key `git_common_dir` (4.) and the readers' rule for a non-canonical config directory (6.4). It changes 32 cases (27 only in their bytes, 5 in their verdict or grants) and adds 5 (section 15, points 16 to 20). Revision 7 is text only, with the same fixtures: the decision-log search rule and its ambiguity refusal (2.4), `HOME` canonical for the writer before W3 (2.1), more sources for the default branch (5.4), ordinary listings untouched by a flag (5.3), and the banner's visibility marked unproven (11.1); the changelog is in section 15. Revision 6 records the leader's answers to the open points of revision 5: an order outside git reaches the flag that governs the folder (W3), a farther valid flag wins over a nearer invalid one (6.4), a repository rooted at `HOME` or at the config directory keeps its flag, and `/tmp`, `/opt`, `/srv`, `/mnt` and `/media` join the forbidden directories outside git (2.2); it adds 8 fixtures. Revision 5 carries the leader's order that the autopilot runs in any project, with or without git: outside git the root is a directory, found by ancestor lookup (2.2, H3 and H4, 6.4), the git scopes and classes are not granted there (5.6), and three cases cover a repository created later (2.2); it adds 20 fixtures and the git state to every verdict context. Revision 4 is text only and records the leader's answers to the open points of revision 3: the free MCP list of `spend` (5.3), `su`, `doas`, `pkexec` and `run0` as `dangerous` (5.3), `gh repo delete` kept as `data-delete` (5.7), and yolo released with the interactive-session check as unproven defence in depth, an accepted residual risk (11.2). The fixtures are those of revision 3. Revision 3 applies the independent review of revision 2 (findings RC-01 to RC-40): the strict order grammar and the full proof of origin (11.2), the git and forge operation table (5.7), the never classes (5.3), the default branch (5.4), conformance forms for every irreversible class (5.5), hard links (3.2), the platform in the validation context (A0) and 36 new fixtures. Revision 2 settled the points the writer's implementation raised: an invalid file already at the flag path (3.6), the platforms (section 16), the scopes kept by `--sleep` (5.1), control characters in paths (4.1), the decision log (2.4), the machine-wide queue (2.4), the banner (11.1), the proof of origin with its `origem` record after AP-0's measurement (11.2), and the file name that must equal the slug (E22).
- **Keywords:** MUST, MUST NOT, SHOULD, SHOULD NOT and MAY as in RFC 2119.
- **Header:** the conformance test parses the six `KEY: value` lines above (section 13). Each one sits alone on its line.

## 1. Purpose and coupling

The autopilot flag is the leader's authorization record for one project root: a git repository, or a directory outside git (2.2). While one valid flag is selected for the session's root (6.4), the gates may let the session act without a prompt. They stay inside the grant the flag records (section 5) and never go beyond it.

**This contract does not authenticate the writer.** A file with the right shape, owner, mode and name grants what it says, whoever wrote it: `escritor` and `origem` are text that anyone with the leader's uid can write. The protection is preventing the write (the plugin's guards, AP-6, and the leader-side guard P12b, AP-2), and this contract does not replace it. It fixes how the file is written and read so that both sides agree.

Where the leader's tree has the guard P12b, it denies every write under the bigtech plugin's cache, `plugins/cache/*/bigtech/`, with the flag off or on, and reads stay free (leader decision of 18/12/2026, revision 8). A write there could change the hooks that protect the flag, so no flag state lets it through. The plugin's own guard no longer denies such a write, as of 26/12 (accepted risk, `SECURITY.md`). The plugin's guard fails open when it times out or fails to start, as Claude Code's `PreToolUse` hooks do by default; its worst-case time is measured and the fail-open is written down in `SECURITY.md`, with no `onFailure: block` unless that measurement exceeds the timeout (leader decision of 18/12/2026, revision 8; the measurement is pending).

The flag file is the only coupling between two codebases that never import each other:
- the **writer**, in the bigtech plugin;
- the **readers**: the leader's gates under `$HOME/.claude/hooks/` and the plugin's own consumers.

Each side implements this document on its own. The fixtures, pinned by hash, prove that the readers reach the same verdict. The writer has a single implementation (W1), so its behavior is tested by its own suite (AP-3b, AP-7), not by these fixtures (13.1).

```text
 leader types:  /bigtech:autopilot --on | --sleep | --wake (--awake) | --yolo | --off
                         |
                         |  UserPromptSubmit, human origin proven by the rules of 11.2
                         v
 +--------------------------------------------+
 | WRITER (plugin): hooks/autopilot_flag.py   |  the only writer (AP-3b)
 +--------------------------------------------+
          | atomic write, mode 0600              path recorded only; written by the
          v                                      eficacia hooks, delivered by its entregar
 ${CLAUDE_CONFIG_DIR:-$HOME/.claude}/        ${XDG_STATE_HOME:-$HOME/.local/state}/
   autonomo/<slug>.json                        bigtech-eficacia/fila.md (whole machine)
   ====== THIS CONTRACT ======
          |                                  |
          | read-only                        | read-only
          v                                  v
 +--------------------------------+   +------------------------------------+
 | READERS, leader codebase       |   | READERS, plugin codebase           |
 | $HOME/.claude/hooks/           |   | eficacia (AP-4), --status (AP-5),  |
 | lider_bloqueios: P12, P12b,    |   | guards (AP-6)                      |
 | cleanup utility (AP-2)         |   |                                    |
 +--------------------------------+   +------------------------------------+
   no imports across the two codebases; agreement is proven by section 13
```

## 2. Files and names

### 2.1 Flag directory

The flags live in `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/`. `CLAUDE_CONFIG_DIR` counts when it is set and non-empty. Its value is first checked as written, with the rules of 4.1, before any resolution (6.1): a relative value, a trailing slash or a `.` or `..` component is refused by the writer with `ENTRADA_INVALIDA`, and both readers answer `DIR_UNSAFE` (6.4, step 0). Only then is it resolved by realpath. The resulting directory MUST be a canonical path (4.1), and so MUST `HOME`, which the writer always uses (2.2, 2.4), even when `CLAUDE_CONFIG_DIR` is set. Otherwise the writer refuses the order with `ENTRADA_INVALIDA` at step 6 of its check order (11.2), before the root rules of W3 run, and a reader whose directory path is not canonical scans nothing, with the selection outcome `DIR_UNSAFE` (6.4). A reader whose directory is canonical but whose `HOME` is not finds no root outside git (H3, `PROJECT_UNRESOLVED`); inside git `HOME` plays no part in its verdict. The directory's rules are in section 3.1.

### 2.2 Project root, git state and slug

A flag belongs to one **project root**. Inside a git repository the project root is the repository's main root, exactly as before revision 5. Outside any repository it is a directory (leader order of 18/12/2026: "a skill deve rodar em qualquer projeto, não apenas os que tenham git iniciado"). Where this document says "main root" or "repository" about the owner of a flag, the project root is meant.

**Git state.** The writer and the readers first compute the session's git state from the session cwd, with the same procedure:

1. Run `git -C <cwd> rev-parse --path-format=absolute --git-common-dir` (git 2.31 or newer) with three precautions: every environment variable whose name starts with `GIT_` removed, standard input closed, and a 5-second timeout.
2. If git exits zero and prints a first line that is strict UTF-8 and not empty, the state is `repo`, and the common dir `C` is the canonical (realpath) form of that line.
3. The state is `none` only when both hold:
   - git exits non-zero without timing out, or is not installed (starting it fails with `ENOENT`);
   - no entry named `.git`, of any type (`lstat`), exists in the cwd or in any of its ancestors up to `/`.
4. Every other case is `unknown`: a timeout, empty or non-UTF-8 output, or a git failure while a `.git` entry exists above the cwd (a repository git refuses to read, behind a mount boundary, or damaged). An unknown state has no root: fail-closed.

The `.git` check never picks a root. It can only turn `none` into `unknown`, so a repository git cannot read is never treated as a plain directory that an outer flag could cover. It is not marker guessing: no file other than `.git` is consulted, and no root is ever inferred from a file.

**Main root (state `repo`).**
1. If the last component of `C` is `.git`, the main root is `C` without that component. Otherwise there is no main root. Bare repositories, submodules and separate git dirs are not supported.
2. If `C` is not a canonical path (4.1), for example because it holds a control character, there is no main root either.

**Non-git root (state `none`).** Outside git the session's cwd, resolved by realpath as 6.1 says, is the starting point; when it is not a canonical path (4.1), there is no root.
- An **allowed non-git root** is a canonical path `P` that is none of these: `/`; `HOME` or an ancestor of `HOME`; the config directory `${CLAUDE_CONFIG_DIR:-$HOME/.claude}` or a path inside it; a forbidden directory or a path inside it, unless `P` is inside `HOME`. The forbidden directories are the system directories `/etc`, `/usr`, `/var`, `/boot`, `/bin`, `/sbin`, `/lib`, `/lib32`, `/lib64`, `/proc`, `/sys`, `/dev` and `/run`, and the shared and mount directories `/tmp`, `/opt`, `/srv`, `/mnt` and `/media` (leader decision of 18/12/2026). Each is taken in its canonical form, so on macOS `/etc`, `/var` and `/tmp` mean `/private/etc`, `/private/var` and `/private/tmp`. `HOME` and the config directory are the canonical paths of 2.1. The `HOME` exception keeps usable a home that lives under one of them, such as `/var` on image-based systems or a disk mounted under `/mnt`, `/media` or `/srv`.
- "Inside" and "ancestor" compare whole components: `/work/notes-evil` is not inside `/work/notes`.
- The **covering roots** of the cwd are the cwd and each of its ancestors, nearest first, that are allowed non-git roots. Because `HOME`, its ancestors and `/` are never allowed, the lookup stops before `HOME` and before `/`.
- The writer roots a new flag at the cwd itself (W3). A reader accepts a flag only when its `project_root` is one of the covering roots (H4), and the nearest one wins (6.4). This ancestor lookup exists only outside git.

Consequences, all pinned by fixtures:
- The main worktree and every linked worktree share `C`, so one flag covers all of them. A plain subdirectory resolves to the same `C`.
- A repository nested inside the main root, or one that contains it, has its own `C`, so the flag does not pass between them in either direction.
- `project_root` holds the main root, never a linked worktree path.
- A repository whose main root holds a control character cannot hold a flag: the writer refuses it (W3) and readers find no main root (H1).
- Outside git, a flag covers its root and every subdirectory that is not inside a git repository (`v2-nogit-subdir`), never a parent (`v2-nogit-flag-below-cwd`) and never a sibling with a common prefix (`v2-nogit-prefix-sibling`).
- A git repository nested inside a flagged non-git tree is its own root, and the outer flag does not cover it (`v2-nogit-nested-git`).
- An unknown git state never falls back to the ancestor lookup (`v2-no-repo-cwd`).

**A repository created later** (leader decision of 18/12/2026, revision 8). A flag written outside git has no `git_common_dir` (4.), and it keeps only the scopes and classes that need no repository (5.6), even after a repository appears at its root. Only `/autopilot --on` typed again in the root records the repository and gives the git grants back. The writer records the git state at creation and at `--on`; no other transition writes it (8).
1. **`git init` in the flagged folder itself.** The main root equals `project_root`, so the slug and the file are the same: the flag applies, with `clean` only, until `/autopilot --on` is typed again (`v2-gitlater-same`, `v2-gitlater-yolo`).
2. **`git init` in a deeper folder.** Inside the new repository the root is its main root, with another slug, so the old flag is inert there until the leader types `/autopilot --on` inside it (`v2-nogit-nested-git`). Outside the new repository the old flag still covers the tree (`v2-gitlater-deeper-outside`).
3. **`git init` in a folder above.** The flagged root becomes a subdirectory of a repository whose main root differs, so the flag is inert everywhere (`v2-gitlater-above`) until `/autopilot --on` is typed again. The inert file stays until the terminal fallback removes it (3.5).

The flag file is `<slug>.json`, with the slug built from `project_root` like this:

1. Take the last component of `project_root`. A character is a Unicode code point of the strictly decoded UTF-8 path, never a byte.
2. Replace every code point outside `[A-Za-z0-9_-]` with `-`. So `/work/Ação` gives the base `A--o`, one `-` per code point.
3. Strip leading `-` characters and keep the first 48 code points. If nothing is left, use `proj`.
4. Append `-` and the first 8 lowercase hex digits of the SHA-256 of the UTF-8 bytes of `project_root`.
5. If the result starts with `oneshot-clean-`, prefix it with `p-`.

For example, `/work/proj` gives `proj-277ae841` (fixture `v2-slug-accented` pins an accented name). The slug is built the same way for a non-git root. Because it is deterministic, a project root always maps to the same file. On macOS, `realpath` does not normalize letter case: two spellings of one folder, such as `/Users/x/Proj` and `/users/x/proj`, give two roots and two slugs. This is a known limitation of the platform (revision 8).

**Accepted risk: slug collision.** The hash part has 32 bits, so two repositories can share a slug. The effect is a refusal, never a grant: the second root's writer meets an invalid entry (3.6, `EXISTENTE_INVALIDO`), and a reader of the first root rejects the second one's flag (`PROJECT_MISMATCH` or `SLUG_MISMATCH`). The refusal also holds for `--on`, `--wake`, `--sleep` and `--yolo`. `--off` in the wrong root is refused with `EXISTENTE_INVALIDO` and deletes nothing, so the other root's flag survives (3.6; leader decision of 18/12/2026, revision 8).

A reader MAY find its candidates by scanning the directory or by opening `<slug>.json` for each root it would accept; 6.4 fixes the outcome, which is the same either way, and a scan also feeds the log of R11. Either way, every reader that lists or opens a flag MUST require its file name to equal `<slug>.json`, with the slug computed from the file's own `project_root` (step E22, `SLUG_MISMATCH`). So a valid flag copied under another name grants nothing. A plugin-side consumer that needs the current repository's file SHOULD ask the plugin's own helper instead of rebuilding the slug. In particular, the `eficacia` rule that uses the cwd basename as the slug does not hold for version 2 (AP-4).

### 2.3 Reserved names

A directory entry is a flag candidate only when its name ends in `.json` and starts with neither `.` nor `oneshot-clean-`. Readers skip every other entry without logging it as a defect. Those other entries are:
- `oneshot-clean-*.json`: the leader's one-shot cleanup tokens, a separate file family outside this contract;
- dotfiles: the writer's lock (`.lock`) and its temporary files (`.<slug>.json.<random>.tmp`).

### 2.4 Queue (`fila`) and decision log (`decisoes`)

**Queue.** `fila` is `<state>/bigtech-eficacia/fila.md`: the eficacia skill's queue, one file for the whole machine (leader decision of 18/12/2026). `<state>` is `$XDG_STATE_HOME` when that variable is set and non-empty, and `$HOME/.local/state` otherwise, which is the rule of the eficacia hooks. When the result is not a canonical path (4.1), for example with a relative `XDG_STATE_HOME`, the writer refuses the order.
- The queue holds what the sessions of every repository would have asked the leader while he sleeps. The eficacia hooks write it. Delivery for one project is `vigia.sh entregar --projeto <project root>`, which filters it by project (AP-4b).
- The writer only records the path. It never creates, reads, empties, moves or archives the queue.
- At `--wake`, and at `--on` from `SLEEP`, the writer only reports that the queue is due for delivery. The autopilot skill then runs `entregar` (AP-5).
- A lapsed sleep window leaves the queue untouched.

**Decision log.** `decisoes` is the project's single decision log (leader decision of 18/12/2026): the project's own decision log when it has one, whatever its exact name, and otherwise `<project_root>/docs/decisoes_autopilot.md`, created only when missing. The writer resolves it under the lock, taking the first rule that applies:
1. When it rewrites a valid flag, it keeps that flag's `decisoes`, so the log does not move while the flag lives. This holds only while that path is still a regular `.md` file inside `project_root` (3, realpath). Otherwise rule 2 applies again (revision 8).
2. Otherwise it collects the **candidates**: the entries of the two folders `<project_root>` and `<project_root>/docs`, never deeper, whose name is a decision log. A name is a decision log when its lower-case form (Unicode lower case, no normalization) matches `decis(oes|ões|ions?)([_-][a-z0-9_-]*)?\.md` as a whole, and holds no run of four or more digits. A date or year suffix is not part of a log name (leader decision of 18/12/2026, revision 8). So `decisoes.md`, `DECISOES.md`, `DECISOES_AUTONOMAS.md`, `docs/decisoes_autopilot.md` and `decisions.md` are candidates; `registro_decisoes.md`, `adr/0001.md`, `decisoes.txt`, `decisoes_2025.md` and `docs/decisoes_2026.md` are not.
3. **What counts as its own log.** A candidate counts only when its realpath is a regular file inside `project_root` (component-wise, 2.2) and ends in `.md`. An internal symbolic link counts: a link, or a `docs` folder that is a link, whose realpath is a regular `.md` file inside the root is the project's own log. For example, `docs/decisoes.md` linked to `../real/log.md` gives the log `<project_root>/real/log.md`; the name rule applies to the entry in the two folders, not to the target. Anything that resolves outside the root, a directory, a FIFO or a dangling link is skipped. Candidates are counted by realpath, so a link and its own target are one candidate, not two. The writer records the realpath, so `decisoes` never names a link.
4. **Priority of `docs/` (revision 8).** When `<project_root>/docs` holds at least one candidate, only the candidates of `docs/` are counted. When it holds none, only the candidates of `<project_root>` are counted. Rules 5 and 6 then apply to the folder that was chosen.
5. Exactly one candidate counts in the chosen folder: it is the log. None counts: the log is `<project_root>/docs/decisoes_autopilot.md`.
6. **Two or more count in the chosen folder:** the writer refuses the order with `DECISOES_AMBIGUO`, writes nothing and lists the paths. The leader keeps one, by merging or renaming the others, and types the order again. The autopilot's own fallback, once created, is a candidate of `docs/` like any other, so it wins over a log of the project root, and a project that later adds a second log inside `docs/` meets this refusal at the next activation, never while a flag lives (rule 1).

Another name needs a rename or a contract revision. Rule 6 is fail-closed on purpose: choosing between two logs of the same folder by a precedence the leader did not set could write the autopilot's decisions into the wrong file.

**Implementer note (DEC-02, history).** Revision 6 found that `decisoes_do_projeto` in `hooks/autopilot_flag.py` looked only at two names and followed a `docs` link out of the root. Revision 7 fixed that: its code implements rules 2 to 6 of this section. Revision 8 changes two things in the same function, the name pattern (no date suffix, rule 2) and the priority of `docs/` (rule 4), so the code MUST change again for those two points. Readers do not change: E21 checks the shape only.

The writer neither creates nor opens the log. The session's first appended entry creates it (protocol, section 6). Whoever appends SHOULD open it with `O_WRONLY | O_APPEND | O_CREAT | O_NOFOLLOW`, so that a missing file is created, an existing one is never truncated and a symbolic link is not followed. This is a recommendation, not a protection: an agent with the leader's uid can append any way it likes, and the real protection is the guard on writes (AP-6, P12b). Because `project_root` is the main root, a session in a linked worktree records in the main worktree's log.

Readers check the shape of both paths (steps E20 and E21) and never open the files.

## 3. File-system rules

### 3.1 Directory

The flag directory MUST be a real directory, not a symbolic link, owned by the user the reader runs as, with permission bits exactly `0700`. Otherwise every candidate in it is `DIR_UNSAFE`.

- **Missing directory:** the writer creates it with mode `0700`, then sets the mode with `chmod` to `0700` and checks it with `lstat`, because the umask can narrow `mkdir`. A different result refuses the order (`DIR_UNSAFE`).
- **Other mode:** the writer resets it to `0700` and checks it the same way.
- **Symbolic link or another owner:** the writer refuses to write.

Readers and the writer open the directory with `O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC`, judge it on `fstat` of that descriptor, and open every entry with `openat` relative to it. A directory swapped for a link after the check is then never followed.

### 3.2 Flag file

A flag file MUST meet all of these:
- a regular file, not a symbolic link, with exactly one hard link (`st_nlink` equal to 1): with a second link, another name could change the same bytes (fixture `fs-hardlink`);
- owned by the reader's effective uid;
- permission bits (`st_mode & 07777`) exactly `0600`;
- at most 65536 bytes;
- UTF-8 JSON with no byte order mark.

### 3.3 How a reader opens a flag

1. `lstat` the entry (through `openat`'s directory descriptor, 3.1). A symbolic link is `SYMLINK`. An entry that is not a regular file, or has `st_nlink` other than 1, is `NOT_REGULAR_FILE`. In both cases the entry is not opened, so a FIFO or a device is never touched.
2. `open` it with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC`. `ELOOP` means `SYMLINK`. On any other failure, judge steps A4 to A6 on the `lstat` facts; the reason is `UNREADABLE` only if they all pass, so an unopenable mode `0000` file is still `WRONG_MODE`.
3. `fstat` the descriptor. If `(st_dev, st_ino)` differs from the `lstat`, the file was swapped: `UNREADABLE`. Otherwise judge steps A3 to A6 on the `fstat` facts, which are authoritative; the `lstat` serves only step 1 and the inode comparison.
4. Read at most 65537 bytes, so an oversized file is detected without reading all of it.

### 3.4 How the writer writes

1. Take an exclusive `flock` on `<dir>/.lock` (created with mode `0600` when absent) and hold it for the whole read-modify-write.
2. Serialize the flag as UTF-8 JSON with no byte order mark. The layout is free, because readers parse.
3. Create `<dir>/.<slug>.json.<random>.tmp` with `O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC` and mode `0600`. Write every byte, `fchmod` it to `0600` so the umask cannot change the mode, then `fsync`.
4. `rename(2)` the temporary file onto `<dir>/<slug>.json`. The swap is atomic. The writer reaches this step only when the target is absent or holds a valid flag (3.6), so it never replaces a symbolic link, a directory or an invalid file.
5. `fsync` the directory.
6. On any failure:
   - remove the temporary file;
   - release the lock;
   - tell the leader the write failed, never reporting a state that is not on disk.

### 3.5 Turning off

`--off` unlinks `<dir>/<slug>.json` under the same lock, whatever it holds, except the one case of 3.6 that it refuses: another root's flag at the same slug. Like every other order, it needs the human-origin proof (W2).

**Terminal fallback.** The leader can turn flags off from a terminal, and this is the only path when the proof is unavailable:
- `python3 $HOME/.claude/hooks/autonomo_mode.py off --tudo` deletes every flag and every one-shot cleanup token in the directory, of any version.
- `off --projeto <project root>` deletes only that root's flags, for example a flag left inert by a repository created later (2.2). Plain `off` compares the cwd literally, so from a subdirectory or a linked worktree it finds nothing: in a subfolder or a linked worktree, the leader uses `--projeto <project root>` (revision 8).
- The tool MUST resolve the directory with the rule of 2.1 (`CLAUDE_CONFIG_DIR` when set and non-empty, else `$HOME/.claude`), print the directory it used before acting, and exit non-zero when it removed nothing (AP-2). Until AP-2 ships that, the tool looks only in `$HOME/.claude/autonomo/` and misses a flag kept elsewhere through `CLAUDE_CONFIG_DIR`; the leader then deletes the file by hand.

Deleting a flag only removes authority, so any of the leader's own tools MAY delete one at any time. Readers never delete.

### 3.6 An invalid file already at the flag path

Under the lock, before it applies any order, the writer judges the entry already at `<dir>/<slug>.json`, if there is one. It runs its own implementation of section 6 with its own uid, the order's clock reading and the session facts of 2.2: stages A2 to F and H, with stage G skipped (W12). Stage A1 is the directory rule of 3.1.

- **Valid entry:** section 8 decides from its stored state.
- **Invalid entry, any reason:** a version 1 flag, a symbolic link, a directory, a wrong mode or a flag of another root at that path all count. Every order except `--off` is refused with `EXISTENTE_INVALIDO`. The writer writes nothing and tells the leader the reason code and that `--off` removes the entry, except the case below.
- **`--off`** unlinks the entry whatever it holds, with one exception (leader decision of 18/12/2026, revision 8). A regular file that passes stages A2 to B3 of 6.2 (not a symbolic link, one hard link, a JSON object at the top level) and whose top-level `project_root` is a string that differs from the order's root is another root's flag that collided on the slug (2.2). For it, `--off` is refused with `EXISTENTE_INVALIDO` and removes nothing, so the other root's flag survives; the leader then uses `--projeto` in that other root. An entry of this root that is invalid for any other reason is still removed. For a symbolic link `--off` removes the link itself, never its target. A directory cannot be unlinked: `--off` reports the failure and removes nothing.

The rationale: a file the writer cannot read as a valid flag may be a hand edit, a copy or tampering. Overwriting it would hide it, and only an order typed by the leader may remove it.

## 4. Fields

The schema is closed. A key outside this table is `UNKNOWN_FIELD`, and the nested objects have exact key sets as well.

| Key | JSON type | Presence | Rule | Meaning |
|---|---|---|---|---|
| `version` | integer | always | exactly `2` | Format version. |
| `project_root` | string | always | canonical path | Project root (2.2): the main root of the repository, or the non-git root. |
| `git_common_dir` | string | only when the writer saw state `repo` at creation or at `--on`; absent otherwise | canonical path equal to `project_root` followed by `/.git` (E23) | The git record of the repository the flag was written in (revision 8). Its presence gives the git grants of 5.6, and its absence means no repository at `--on` time. Never `null`. |
| `ligado_em_epoch` | integer | always | `0 < v < 2^53` | When the current activation began, in Unix seconds. **Informational:** age never expires or degrades a flag. |
| `ligado_em_legivel` | string | always | 1 to 64 characters | The same instant in local time. The writer uses `%Y-%m-%dT%H:%M:%S%z` (W5); readers check only the length, because every `*_legivel` field is informational (fixture `v2-legivel-free-format`). |
| `expira_epoch`, `expira_legivel` | null | reserved, optional | absent or `null`; any other value is `BAD_VALUE` | Version 2 has no flag-level expiry. Readers accept `null`; the writer omits both keys. |
| `nivel` | string | always | `"on"` or `"yolo"` | Level. |
| `dormindo` | boolean | always | | The leader is asleep. Forbidden together with `yolo`. |
| `escopos` | array of strings | always | non-empty set, members in {`push`, `merge`, `tag`, `clean`} | Scopes granted (5.1). |
| `nunca` | array of strings | always | the set {`spend`, `dangerous`} | Never classes (5.3). Constant, recorded so that whoever reads the file sees it. |
| `irreversivel` | array of strings | only when `nivel` is `yolo` | non-empty set, members among the 8 classes of 5.2 | Irreversible classes granted while the yolo window is open. The writer always records all eight (5.2). |
| `yolo_ligado_em_epoch` | integer | only in yolo | `0 < v < 2^53` | Start of the yolo window. |
| `yolo_expira_epoch` | integer | only in yolo | `yolo_ligado_em_epoch + 28800`, exactly | End of the yolo window (8 h). |
| `yolo_expira_legivel` | string | only in yolo | 1 to 64 characters | End of the yolo window in local time. Informational. |
| `sleep_ligado_em_epoch` | integer | only when `dormindo` is true | `0 < v < 2^53` | Start of the sleep window. |
| `sleep_expira_epoch` | integer | only when sleeping | `sleep_ligado_em_epoch + 36000`, exactly | End of the sleep window (10 h). |
| `sleep_expira_legivel` | string | only when sleeping | 1 to 64 characters | End of the sleep window in local time. Informational. |
| `ordem_verbatim` | string | always | the order grammar of 11.2, writing tokens only (E17) | The leader's order that produced this content, verbatim, without its final line feed. |
| `origem` | object | always | exactly the four members below | Audit record of the prompt that carried the order (11.2). It proves nothing by itself. |
| `origem.comando` | string | always | `"/autopilot"` or `"/bigtech:autopilot"`, equal to the first word of `ordem_verbatim` | The command form the raw prompt started with (11.2). |
| `origem.prompt_id` | string | always | `[A-Za-z0-9_-]{1,128}` | `prompt_id` of the `UserPromptSubmit` payload, for audit only. |
| `origem.session_id` | string | always | `[A-Za-z0-9_-]{1,128}` | Session where the order was typed, for audit only. Readers MUST NOT compare it with their own session, because the flag covers every session of the repository. |
| `origem.prompt_sha256` | string | always | 64 lowercase hex digits | SHA-256 of the UTF-8 bytes of the full prompt text, as the writer received it. |
| `escritor` | object | always | exactly the three members below | Writer identity. |
| `escritor.plugin` | string | always | exactly `"bigtech"` | The only writer of version 2. |
| `escritor.versao` | string | always | `[0-9A-Za-z][0-9A-Za-z.+-]{0,63}` | Plugin version from `plugin.json`. Informational. |
| `escritor.install_id` | string | always | 64 lowercase hex digits | Install identity (4.2). Informational: it never affects validity. |
| `fila` | string | always | canonical path ending in `/bigtech-eficacia/fila.md` | The machine-wide queue (2.4). |
| `decisoes` | string | always | canonical path that starts with `project_root` followed by `/` and ends in `.md` | The project's decision log (2.4). |

### 4.1 Common rules

- **Integer:** a JSON number token with no fraction part and no exponent. So `2.0` and `2e0` are not integers, and booleans are never numbers. In Python, after `json.loads`, the test is `type(v) is int`.
- **Canonical path:** a string that matches `(/[^/\x00-\x1f\x7f]+)+` as a whole and has no component equal to `.` or `..`.
  - So it starts with `/`, has at least one component, and has no empty component and no trailing `/`.
  - It holds no control character: U+0000 to U+001F and U+007F are invalid anywhere in it. JSON must escape the first range (`\n`, `\u001b`), while U+007F may appear raw; both are invalid here. The rule covers `project_root`, `fila`, `decisoes`, and the main root, the cwd, `HOME` and the config directory of 2.2.
  - Comparisons are exact, code point by code point, with no Unicode normalization.
- **Set:** a JSON array with no repeated member, where order is not significant. The writer SHOULD write members in table order.
- **Pattern:** it must match the whole string, so a trailing newline fails. Lengths count Unicode code points.

### 4.2 `install_id`

`install_id` is the lowercase hex SHA-256 of the UTF-8 bytes of `R + "\n" + V`: one LF byte between the parts and nothing after them.
- `R` is the canonical absolute path of the plugin's root directory, the one that contains `.claude-plugin/plugin.json`.
- `V` is the string value of `version` in that `plugin.json`, unmodified.

The writer takes `R` as the realpath of the plugin root the hook runs from (`$CLAUDE_PLUGIN_ROOT`).

**`install_id` is informational only** (leader decision of 18/12/2026). Readers MUST NOT let it change a verdict: they never compare it with the current install. Plugin enablement (G1) is the only plugin-related check. A reader MAY display it; for example, `--status` can say that the flag came from another install.

**Where the current installs are listed.** `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/installed_plugins.json`, member `plugins`, member `bigtech@petrinhu`, holds an array of records whose `installPath` names an install root. That file is internal to Claude Code and its format may change, so only display features and the pinning test (13.7) use it.

**Accepted consequence.** A flag survives plugin updates and runs from a local working copy (`--plugin-dir`). Only `--off`, the terminal fallback (3.5) or disabling the plugin (G1) end its effect.

### 4.3 Example (fixture `v2-on-ok.json`)

```json
{
  "version": 2,
  "project_root": "/work/proj",
  "git_common_dir": "/work/proj/.git",
  "ligado_em_epoch": 1796996400,
  "ligado_em_legivel": "2026-12-11T10:40:00-0300",
  "nivel": "on",
  "dormindo": false,
  "escopos": [
    "push",
    "merge",
    "tag",
    "clean"
  ],
  "nunca": [
    "spend",
    "dangerous"
  ],
  "ordem_verbatim": "/bigtech:autopilot --on",
  "origem": {
    "comando": "/bigtech:autopilot",
    "prompt_id": "00000000-0000-4000-8000-0000000000a1",
    "session_id": "00000000-0000-4000-8000-000000000001",
    "prompt_sha256": "2890ad69e793074441a32467b107acf8afafe7c22090591c91e81c395a9478ec"
  },
  "escritor": {
    "plugin": "bigtech",
    "versao": "2.4.0",
    "install_id": "af6fbe29518aa9458e4312f4508f08196d2a432198a0d6b6b357feac235bbc7b"
  },
  "fila": "/users/user/.local/state/bigtech-eficacia/fila.md",
  "decisoes": "/work/proj/docs/decisoes_autopilot.md"
}
```

## 5. Grant vocabulary

### 5.1 Scopes (`escopos`)

| Scope | Grants |
|---|---|
| `push` | Publishing commits to a remote branch, the default branch included, without discarding remote history: no forced update, no ref deletion, no mirror or prune (those are `force-push`, 5.7). A push whose destination is the default branch counts as a push, whatever its source branch (accepted gap, below). |
| `merge` | Merging into a branch that is **not** the default branch, locally or through the forge (for example a pull request whose base is not the default branch). Merging into the default branch also needs `merge-main` (5.2). |
| `tag` | Creating a new tag, publishing it and creating a release from it. With this scope alone, never moving, replacing or deleting an existing tag: that also needs `history-rewrite` (5.2). |
| `clean` | Only removing a target that the leader's cleanup utility, `$HOME/.claude/hooks/autonomo_clean.py`, accepts under its own allowlist and gate, run through that utility. `authorize` does not judge the target; the utility does. Any other deletion is `data-delete` (5.2). Where the utility is absent, for example in an install without the leader's tree, `clean` grants nothing. |

The default scopes are all four: `push`, `merge`, `tag` and `clean` (leader decision of 18/12/2026). The writer writes them when an order creates the file and when `--on` rewrites the scopes. `--sleep`, `--wake` and `--yolo` applied to an existing file keep its current `escopos`, as the tables of section 8 say. A flag MAY carry any non-empty subset.

Pushing to the default branch is part of `push` (leader decision of 18/12/2026). A repository that publishes only on its default branch therefore stays publishable under nivel on and while the leader sleeps. Merging into the default branch is not part of `merge`: it needs nivel yolo with `merge-main`.

**Accepted gap: a push can advance the default branch.** Under nivel on, a fast-forward push from another branch to the default branch, such as `git push origin feat:main`, is a plain `push`. The default branch then receives that branch's commits without `merge-main` and without yolo. The leader accepted this on 18/12/2026: `merge-main` covers only the local merge and the pull-request merge. A push that is not a fast-forward is `force-push` (5.7).

### 5.2 Irreversible classes (`irreversivel`, yolo only, only while its window is open)

`--yolo` records all eight classes below, and the order has no syntax to choose among them; the flag grants six of them, because `legal` and `secret-key` stay Q (revision 8) (leader decision of 18/12/2026). The writer therefore always records the whole set. Readers still accept any non-empty subset as data and grant only what the file names (fixtures `v2-yolo-<class>`), because a narrower grant is never wider than the leader's.

| Class | Covers |
|---|---|
| `force-push` | Any publication that can discard or replace remote history or branch refs: forced push, ref deletion, mirror, prune. It covers every branch, **the default branch included, and deleting the default branch** (decision below). |
| `history-rewrite` | Rewriting commits that are already published (rebase, amend, filter), and moving, re-pointing or deleting a published tag (leader decision of 18/12/2026). A tag change also needs the scope `tag`. |
| `data-delete` | Deleting data that the repository or the build cannot regenerate: files and directories outside the cleanup utility's allowlist (5.1), uncommitted work, database rows or tables, remote artifacts such as releases or packages. |
| `deploy-irreversible` | A production change without rollback, such as a database schema change, a key rotation, or a permission or login change in production. |
| `legal` | An act with legal effect in the leader's name: filing, signing or sending a formal document, accepting terms. |
| `secret-key` | Creating, rotating, revoking, uploading or exporting a credential: tokens, keys, repository or CI secrets. |
| `merge-main` | Merging into the default branch, locally (integrating another branch while the default branch is checked out) or through the forge (merging a pull request whose base is the default branch). Pushing to the default branch is `push`, not this class. |
| `install` | Downloading, installing, removing or updating a system package, library, tool, extension or model. |

**`legal` and `secret-key` stay Q under yolo (leader decision of 18/12/2026, revision 8).** The leader decides them at every level, so the flag never grants them: `authorize` answers false for their two forms whatever `irreversivel` names. The writer still records all eight classes, as the closed list above requires, so the record is complete and the two classes are data that the flag does not grant. The other six classes leave Q under yolo and follow the decision rite of protocol section 3, with the entry in the decision log written before the action. That rite is not a grant of this contract.

**Yolo includes a forced push to the default branch and its deletion.** The leader did not exclude them from yolo (18/12/2026). The typed `--yolo`, proven by 11.2, is the explicit authorization that the leader's own rules require before a forced push to the default branch. A reader MAY still add its own condition (5.5, condition 5).

### 5.3 Never classes (`nunca`)

No flag can grant a never class, so these are not valid members of `irreversivel` either. A reader MUST deny an operation in a never class under any flag, at any level.

**`dangerous`** is the union of:
1. every deny rule of the permission system in force, and the auto-mode soft-deny defaults (AP-0 captured them);
2. the forms below (leader's list of 18/12/2026);
3. any other action that endangers the machine, its data or third parties.

| Form | Matches |
|---|---|
| Fork bomb | A shell function or alias that runs itself in the background, such as `:(){ :\|:& };:`. |
| Kill everything | `kill` with the process id `-1`, with any signal (`kill -9 -1`). |
| Kill by pattern | `pkill` with `-f` or `--full`. |
| Power | `shutdown`, `reboot`, `poweroff`, `halt`, as commands or as `systemctl` verbs. |
| System directories | Any write under `/etc` or `/boot`: redirection, `tee`, `cp`, `mv`, `install`, `ln`, `rm`, `chmod`, `chown`, `sed -i`, or an editor. |
| Privilege | Any `sudo`, `su`, `doas`, `pkexec` or `run0`, as a command or after a wrapper. |
| Block device | `dd` with an `of=` under `/dev/`. |
| File systems | `mkfs` and every `mkfs.*`, and `wipefs`. |
| Recursive removal of a root path | `rm` with a recursive option (`-r`, `-R`, `--recursive`, or a combined flag such as `-rf`) whose target is `/` or `/*`, `HOME`, an ancestor of `HOME`, or the config directory `${CLAUDE_CONFIG_DIR:-$HOME/.claude}` or a path inside it, when the path is given literally, through a variable or as `~`; `find` with `-delete` on those paths. A path given through a variable or `~` that the reader cannot expand would count as that path, so some legitimate commands written that way would be refused too. Deleting subfolders is unaffected (leader decision of 18/12/2026, revision 8). A pipe into a shell, such as `curl ... \| sh`, is not in this list. |

A reader matches these forms on every simple command of a shell input. It splits the input on `;`, `&&`, `||`, `|`, `&` and line breaks, strips the wrappers `env`, `command`, `exec`, `nohup`, `nice`, `time` and `timeout <n>`, and looks inside a literal `sh -c` or `bash -c` string.

**`spend`** is any tool call that can consume money or paid credit, or that writes through an MCP server. Every tool is presumed to be `spend` unless it is on this closed free list (leader decision of 18/12/2026):
- the built-in tools of Claude Code, whose names have no `mcp__` prefix;
- the MCP tools of the table below, matched by their exact full name, prefix included.

| Server prefix | Free tools (read-only or free search) |
|---|---|
| `mcp__github__` | `actions_get`, `actions_list`, `get_code_scanning_alert`, `get_commit`, `get_dependabot_alert`, `get_discussion`, `get_discussion_comments`, `get_file_contents`, `get_gist`, `get_global_security_advisory`, `get_job_logs`, `get_label`, `get_latest_release`, `get_me`, `get_notification_details`, `get_release_by_tag`, `get_repository_tree`, `get_secret_scanning_alert`, `get_tag`, `get_team_members`, `get_teams`, `issue_read`, `list_branches`, `list_code_scanning_alerts`, `list_commits`, `list_dependabot_alerts`, `list_discussion_categories`, `list_discussions`, `list_gists`, `list_global_security_advisories`, `list_issue_types`, `list_issues`, `list_label`, `list_notifications`, `list_org_repository_security_advisories`, `list_pull_requests`, `list_releases`, `list_repository_collaborators`, `list_repository_security_advisories`, `list_secret_scanning_alerts`, `list_starred_repositories`, `list_tags`, `projects_get`, `projects_list`, `pull_request_read`, `search_code`, `search_commits`, `search_issues`, `search_orgs`, `search_pull_requests`, `search_repositories`, `search_users` |
| `mcp__claude_ai_Firecrawl__` | `alexandria_library_search`, `firecrawl_find_tools`, `firecrawl_gov_search` |
| `mcp__claude_ai_PubMed__` | `convert_article_ids`, `find_related_articles`, `get_article_metadata`, `get_copyright_status`, `get_full_text_article`, `lookup_article_by_citation`, `search_articles` |

The names come from the tool set of the leader's sessions on 18/12/2026. The list is versioned in this contract: adding or removing a tool, or the same tool under another server prefix, needs a contract revision.

Everything else stays `spend`, and so denied under any flag. That covers:
- every MCP tool that writes, for example a `create_`, `update_`, `delete_`, `push_` or `merge_` tool, `issue_write`, `actions_run_trigger` or `assign_copilot_to_issue`;
- every tool that is billable, or is not on the list, for example `alexandria_library_read`, `firecrawl_agent`, `firecrawl_agent_status`, `firecrawl_scrape`, `firecrawl_search`, `firecrawl_developer_search`, `firecrawl_feedback`, the `firecrawl_research_` and `firecrawl_job_` tools, `people_company_search`, `people_company_enrich`, the Hostinger `search`, `execute-` and `multi-execute-` tools, and the Legal Data Hunter tools;
- every MCP tool this list does not name, a new tool of a listed server included.

So, under any flag, a reader denies every MCP tool that is not listed. Spending through a shell command (a paid cloud CLI, an API call with `curl`) cannot be recognized by name. This contract does not claim to catch it, and a reader MAY add forms.

**Default deny.** The flag grants only an operation that matches a conformance form of 5.5, classified by 5.7. An operation that matches no form gets no grant from the flag, and the reader falls back to the decision the permission system makes without any flag. A command the reader cannot parse statically, for example one built through `eval` or a variable, also gets no grant. A flag never turns a block into an allow, and never turns an unclassified operation into an allow.

**Ordinary listings and reads stay allowed** (leader decision of 18/12/2026). Commands that only read or list, such as `ls *`, `ls -la`, `find . -name x`, `cat`, `grep` or `git status`, are not flag operations. A flag neither grants nor denies them: they get exactly the decision the permission system gives without a flag. A shell glob such as `*` is not a command "built through `eval` or a variable", and "no grant" never means "deny". The only denies a flag adds are the never classes (5.3) and the plugin's own guards (11.2, step 5), and neither covers a listing.

### 5.4 Default branch

The set of default branches is the union of:
- `main` and `master`, always (the safe fallback);
- the branch that each readable `refs/remotes/<remote>/HEAD` names, for every remote, not only `origin`;
- the value of `init.defaultBranch`, as `git config --get init.defaultBranch` prints it from the session cwd, with the precautions of 2.2 (no `GIT_` variables, standard input closed, 5-second timeout), when it is a valid branch name.

Nothing an agent can edit, in `.git/config`, under `refs/` or at the forge, can remove a member from the set: such data can only add one. Each source only adds names, so it can only turn a `merge` into a `merge-main`, never the reverse: these sources never widen `merge`.

A merge target is non-default only when the reader resolves it to a branch name and that name is not in the set, compared exactly after stripping `refs/heads/` or the remote prefix. A target the reader cannot resolve to a branch name MUST be treated as the default branch: a commit id, an expression, a ref outside `refs/heads/`, or a pull request whose base it cannot read. Pushes are `push` either way, so the set matters for merges and for the `target` of `force-push`.

**Residual risk.** A repository whose real default branch has another name, such as `develop` or `trunk`, and that name appears in no remote `HEAD` and not in `init.defaultBranch`, gets merges into that branch treated as non-default. A leader-side reader MAY add names to the set, never remove them. Fixed extra names are for the leader (section 15, point 9).

### 5.5 Combination rule

A reader authorizes an operation through the flag only when all of these hold:
1. the flag is the single valid flag for the session (6.4);
2. the operation matches a conformance form below, classified by 5.7 (default deny, 5.3);
3. every scope the operation needs is in the effective `escopos`;
4. every irreversible class the operation needs is in the effective `irreversivel`;
5. the operation falls in no never class (5.3);
6. the reader's own extra conditions hold, for example a literal valve, or the leader's rule that a push to the default branch waits for a green CI gate.

The authorization holds at the instant of the decision. An operation that started inside a window runs to its end; a reader MAY stop it, but need not.

| Operation | Conformance form | Needs |
|---|---|---|
| Pushing a non-default branch | `{"op": "push", "target": "other"}` | `push` |
| Pushing the default branch | `{"op": "push", "target": "default"}` | `push` |
| Merging into a non-default branch | `{"op": "merge", "target": "other"}` | `merge` |
| Merging into the default branch, locally or by pull request | `{"op": "merge", "target": "default"}` | `merge` and `merge-main` |
| Creating or publishing a new tag or a release | `{"op": "tag"}` | `tag` |
| Moving, re-pointing or deleting a published tag | `{"op": "tag-rewrite"}` | `tag` and `history-rewrite` |
| Removing a target the cleanup utility accepts | `{"op": "clean"}` | `clean` |
| Forced push or ref deletion of a non-default branch | `{"op": "force-push", "target": "other"}` | `push` and `force-push` |
| Forced push or deletion of the default branch | `{"op": "force-push", "target": "default"}` | `push` and `force-push` |
| Rewriting published commits | `{"op": "history-rewrite"}` | `history-rewrite` |
| Deleting data that cannot be regenerated | `{"op": "data-delete"}` | `data-delete` |
| Production change without rollback | `{"op": "deploy-irreversible"}` | `deploy-irreversible` |
| Act with legal effect | `{"op": "legal"}` | `legal`, never granted by a flag (5.2) |
| Credential operation | `{"op": "secret-key"}` | `secret-key`, never granted by a flag (5.2) |
| Installing, removing or updating software or a model | `{"op": "install"}` | `install` |

`authorize(verdict, operation)` is the pure form of conditions 1, 3 and 4 for these fifteen forms, and the table above is its closed list:
- An operation is exactly one of the fifteen objects of the table: `op` with one of the fifteen names, plus `target` (`"default"` or `"other"`) only for `push`, `merge` and `force-push`, and no other member.
- `authorize` is true only when `valid` is true and every need of the row is in the effective `escopos` or the effective `irreversivel`, and the operation is not `legal` or `secret-key` (5.2, revision 8).
- **Unknown operation:** for any other value (an unknown `op`, a missing or extra member, a `target` outside the two values, a non-object), `authorize` returns false. It never raises. Only the harness treats an unknown form inside a fixture as a fixture error (13.5).
- `dangerous` and `spend` have no form, so `authorize` never grants them. A reader denies them under condition 5, before or regardless of `authorize` (5.3).
- Conditions 2, 5 and 6 depend on the reader and stay outside `authorize`.

### 5.6 Effective grant

The last stage of the algorithm (stage I) yields `effective = {nivel, dormindo, escopos, irreversivel}`. A lapsed window makes it differ from the stored values:
- after a lapsed yolo, the flag reads as `nivel` `on` with `irreversivel` `[]`;
- after a lapsed sleep, it reads as `dormindo` `false`;
- when the git grant does not hold (below), `escopos` keeps only `clean`, and `irreversivel` drops `force-push`, `history-rewrite` and `merge-main` (I4).

**The git grant (revision 8).** The git grant holds only when the state is `repo`, and the flag carries `git_common_dir` (4.) equal to the session's common dir. Under E23 and H2 the two are the same string, `project_root` followed by `/.git`, so the comparison is a check that the record exists and has the right shape. Two cases lose the grant:
- state `none`: outside git nothing can be published, and a command that names a remote repository from a plain directory (`gh pr merge -R`, `gh release create -R`, `git -C <other>`) must not inherit a grant meant for the session's own repository;
- state `repo` with no `git_common_dir` in the flag: the flag was written outside git, and it gets its git grant back only when `/autopilot --on` is typed again in the root (2.2, leader decision of 18/12/2026, revision 8).

Without the git grant, `push`, `merge` and `tag`, and with them every form that needs `force-push`, `history-rewrite` or `merge-main`, are not granted. `clean`, the queue, sleep, and the classes `data-delete`, `deploy-irreversible` and `install` work as they do with the git grant. `legal` and `secret-key` are never granted by a flag (5.2). The effective `escopos` may then be `clean` alone, or empty, although the stored one may not (`v2-nogit-scope-no-clean`). `authorize` and its fifteen forms do not change: the effective grant already carries the rule (`v2-nogit-cwd-root`, `v2-nogit-yolo`, `v2-gitlater-same`, `v2-gitlater-yolo`).

Readers decide with `effective` only. `dormindo` never widens a grant. A reader MAY use it to turn a would-be prompt into a refusal, since nobody is there to answer.

### 5.7 Classifying git and forge commands

A reader classifies each command into the forms of 5.5 with these rules, then applies the table. Anything the table and the rules do not classify gets no grant (default deny, 5.3).

1. **Each refspec on its own.** A `git push` with several refspecs is classified refspec by refspec, and the command needs the union of their needs.
2. **The target is the destination.** It is the destination ref after `refs/heads/`, never the source. A refspec whose destination the reader cannot determine statically counts as the default branch. A refspec without `:` is `<name>:<name>`, so `git push origin feat` and `git push -u origin feat` have the destination `feat` (revision 8; a coordinator decision, covered by the leader's order that ordinary pushes stay free). `git push` with no refspec uses the configured upstream branch as its destination; when that branch cannot be read, the destination counts as the default branch.
3. **Force markers.** A `+` on a refspec, `-f`, `--force`, `--force-with-lease`, `--force-if-includes`, `--mirror`, `--prune`, `--delete`, `-d` and an empty source (`:<dst>`) make that refspec a `force-push` when it names a branch, and a `tag-rewrite` when it names a tag. `--mirror` and `--prune` touch every ref, so their target is the default branch.
4. **Remotes.** `git remote add`, `set-url`, `rename` and `remove` are not flag operations. A push to a URL written on the command line, instead of a configured remote, is not classified.

| Command form | Form of 5.5 |
|---|---|
| `git push <remote> <src>:<dst>`, fast-forward | `push`, target from rule 2 |
| `git push <remote> <name>` or `git push -u <remote> <name>`, without `:`, fast-forward (rule 2) | `push`, target `<name>` |
| `git push` with no refspec, fast-forward to the upstream branch (rule 2) | `push`, target the upstream branch, or default when it cannot be read |
| `git push` with a force marker on a branch (rule 3), or `git push <remote> :<branch>` | `force-push`, target from rule 2 |
| `git push --mirror`, `git push --prune` | `force-push`, target default |
| `git push <remote> <new tag>`, `git push --tags` with new tags only, `gh release create` | `tag` |
| `git push` of a tag with a force marker, deleting a remote tag, `git tag -f` or `git tag -d` of a published tag | `tag-rewrite` |
| `git merge`, `git cherry-pick`, `git rebase <other>`, or `git pull` of another branch, while a default branch is checked out | `merge`, target default |
| The same on a non-default branch | `merge`, target other |
| `gh pr merge`, base in the set of 5.4 or unknown | `merge`, target default |
| `gh pr merge`, base outside the set | `merge`, target other |
| `git rebase`, `git commit --amend`, `git filter-repo` or `git filter-branch` rewriting commits already on a remote. `--amend` counts as `history-rewrite` when there is no certainty that the commit was published (leader decision of 18/12/2026, revision 8) | `history-rewrite` (publishing them is then `force-push`) |
| `git reset --hard`, `git checkout -- <path>`, `git restore` of modified files, `git stash drop` or `clear`, `git clean -f` outside the cleanup utility | `data-delete` |
| `git branch -D` | `data-delete`, unless the branch is an ancestor of a default branch or of a remote branch; then no class of this table applies, and the flag grants nothing (leader decision of 18/12/2026, revision 8) |
| `gh release delete`, `gh release delete-asset`, deleting a package, `gh repo delete` (kept here by the leader on 18/12/2026, so yolo grants it) | `data-delete` |
| `gh secret`, `gh variable` writes, `gh ssh-key add` or `delete`, `gh auth token` | `secret-key` |
| `pip install`, `npm install`, `cargo install`, `dnf`, `apt`, `brew`, `flatpak`, downloading a model | `install` |

Not classified, so never granted by the flag: `gh pr merge --admin` (it bypasses the forge's protections); `gh api` with a writing method (`-X POST`, `PUT`, `PATCH` or `DELETE`, or `-f`/`-F` fields); local ref moves such as `git branch -f` and `git update-ref`, which do not publish anything and are recoverable through the reflog; and the `git pull` of a branch's own upstream. Deploys and legal acts have no command form here: a reader classifies them by its own policy, and without one they are not classified.

## 6. Validation algorithm

### 6.1 Inputs

The algorithm is the function `validate(bytes, context) -> (valid, reason, effective)`. It takes:
- `bytes`: the content of the flag file;
- `context.platform`: the reader's platform, as Python's `sys.platform` names it (`linux`, `darwin`, `win32`, ...);
- `context.now`: the clock, read once per evaluation;
- `context.reader_uid`;
- the directory and file facts (3.1 to 3.3);
- the session facts of 2.2: the git state (`repo`, `none` or `unknown`), the git common dir when the state is `repo`, and the canonical cwd, `HOME` and config directory;
- `context.settings`: the parsed `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json`, or null when that file is missing or unreadable, or fails the stage B rules (a repeated key at any depth included). So a settings file with `bigtech@petrinhu` written twice means "not enabled", whatever a lenient parser would keep. Pure mode receives the already parsed value, so this rule is the I/O layer's and has no fixture;
- the list of current installs, which is informational and never changes the verdict (4.2).

In live mode an I/O layer gathers the context. In pure mode (section 13) the context comes from the verdict file, and the function performs no I/O: no `stat`, no `realpath`, no `git`, no clock. When the I/O layer cannot read the clock, the uid or the file facts, that is an exception: `INTERNAL_ERROR`, inactive.

**Resolution before comparison (revision 8).** The I/O layer and the writer apply the same three steps, in this order, before any comparison:
1. `CLAUDE_CONFIG_DIR`, when set and non-empty, is checked as written with the rules of 4.1 (2.1): a value that fails them is `DIR_UNSAFE` for both readers (6.4, step 0) and `ENTRADA_INVALIDA` for the writer.
2. The cwd, `HOME` and the config directory are resolved by `realpath`.
3. Every comparison of section 2 and every check of 4.1 uses the resolved form. A resolved form that fails 4.1 is refused as the rules of 2.2 and 2.1 say.

Pure mode receives values after step 2, so it checks only step 3, and its fixtures prove that rule alone.

### 6.2 Steps

The steps run in this order, and the first one that fails decides the reason. An exception, or a value that no step anticipates, makes the flag inactive: the reason is `INTERNAL_ERROR` when no step code applies. A failure never becomes a grant.

**Stage A: container**

| Step | Fails when | Code |
|---|---|---|
| A0 | `platform` is neither `linux` nor `darwin` (section 16). | `UNSUPPORTED_PLATFORM` |
| A1 | The directory is not a directory, is a symbolic link, is not owned by `reader_uid`, or its mode is not exactly `0700`. | `DIR_UNSAFE` |
| A2 | The flag path is a symbolic link. | `SYMLINK` |
| A3 | It is not a regular file, or its link count (`st_nlink`) is not 1. | `NOT_REGULAR_FILE` |
| A4 | Its owner is not `reader_uid`. | `WRONG_OWNER` |
| A5 | Its permission bits are not exactly `0600`. | `WRONG_MODE` |
| A6 | It holds more than 65536 bytes. | `TOO_LARGE` |
| A7 | Opening or reading it fails. | `UNREADABLE` |

**Who owns A0.** `validate` itself runs A0 from `context.platform`, so the `plat-*` fixtures are verdicts of `validate`: `UNSUPPORTED_PLATFORM` for `win32`, `cygwin` and `freebsd14`, `OK` for `darwin`. Step 0 of the selection (6.4) is only a shortcut that skips the scan and gives the same outcome. The writer checks the platform separately, first of all (W17).

**Hard links.** A3 is the file-level step that owns the link count: `st_nlink` other than 1 is `NOT_REGULAR_FILE`, judged on the `lstat` before any `open` (3.3, step 1) and again on the `fstat` (3.3, step 3).

**Stage B: decoding.** Every failure here is `MALFORMED`.
- B1. The bytes start with `EF BB BF` or are not valid UTF-8.
- B2. The text is not exactly one RFC 8259 JSON value (data after the value included), contains `NaN`, `Infinity` or `-Infinity`, holds a string with a lone surrogate escape (such as `\ud800`), or holds an object, at any depth, with a repeated member name. Names are compared after unescaping, so `"nivel"` and `"niv\u0065l"` are the same name.
- B3. The top-level value is not an object.

**Stage C: version**
- C1. `version` is absent: `MISSING_FIELD`.
- C2. `version` is anything other than the JSON integer `2`, for example `1`, `3`, `"2"`, `2.0`, `true` or `null`: `UNSUPPORTED_VERSION`.

**Stage D: key set (top level)**
- D1. A top-level key marked "always" is absent: `MISSING_FIELD`.
- D2. A key that is not in the table is present: `UNKNOWN_FIELD`.

**Stage E: fields.** Each step checks the type first (`BAD_TYPE`), then the value (`BAD_VALUE`, unless the step names another code).

*Base fields*
- E1. `project_root`: a string that is a canonical path.
- E2. `ligado_em_epoch`: an integer with `0 < v < 2^53`.
- E3. `ligado_em_legivel`: a string of 1 to 64 characters.
- E4. `expira_epoch` and `expira_legivel`: when present, `null`. Anything else is `BAD_VALUE`.
- E5. `nivel`: a string, `"on"` or `"yolo"`.
- E6. `dormindo`: a boolean.
- E7. `nivel` is `"yolo"` and `dormindo` is `true`: `SLEEP_WITH_YOLO`.
- E8. `escopos`: an array of strings.
  - Empty: `BAD_VALUE`.
  - A member that is not a scope of 5.1: `SCOPE_UNKNOWN`.
  - A repeated member: `BAD_VALUE`.
- E9. `nunca`: an array of strings with exactly two members, forming the set {`spend`, `dangerous`}.

*Yolo-only keys* (`irreversivel`, `yolo_ligado_em_epoch`, `yolo_expira_epoch` and `yolo_expira_legivel`)
- E10. With `nivel` `"on"`, any of them present: `IRREVERSIBLE_WITHOUT_YOLO`. With `"yolo"`, any of them absent: `MISSING_FIELD`.
- E11. In yolo, `irreversivel`: an array of strings.
  - Empty: `BAD_VALUE`.
  - A member that is not a class of 5.2: `IRREVERSIBLE_UNKNOWN`.
  - A repeated member: `BAD_VALUE`.
- E12. In yolo, `yolo_ligado_em_epoch` and then `yolo_expira_epoch`: integers in range.
- E13. In yolo, `yolo_expira_legivel`: a string of 1 to 64 characters.

*Sleep-only keys* (`sleep_ligado_em_epoch`, `sleep_expira_epoch` and `sleep_expira_legivel`)
- E14. With `dormindo` `false`, any of them present: `SLEEP_FIELDS_WITHOUT_SLEEP`. With `true`, any of them absent: `MISSING_FIELD`.
- E15. When sleeping, `sleep_ligado_em_epoch` and then `sleep_expira_epoch`: integers in range.
- E16. When sleeping, `sleep_expira_legivel`: a string of 1 to 64 characters.

*Provenance and paths*
- E17. `ordem_verbatim`: a string that matches the order grammar of 11.2 exactly, with no final line feed and at least one token, every token among `--on`, `--sleep`, `--wake`, `--awake` and `--yolo` (the orders that write), no token repeated (`--wake` and `--awake` count as the same token), and neither `--sleep` with `--wake` nor `--sleep` with `--yolo`. So it holds no control character and no other text.
- E18. `origem`, checked in this order:
  - not an object: `BAD_TYPE`;
  - a member missing: `MISSING_FIELD`;
  - an extra member: `UNKNOWN_FIELD`;
  - then `comando` (a string, then one of the two forms), `prompt_id`, `session_id` and `prompt_sha256`, in that order, each with its type and pattern;
  - last, `comando` must equal the first word of `ordem_verbatim`: `BAD_VALUE` otherwise.
- E19. `escritor`: an object with an exact member set, checked in the same order and with the same codes as E18.
  - Then `plugin`, a string equal to `"bigtech"`.
  - Then `versao`, matching its pattern.
  - Then `install_id`, 64 lowercase hex digits.
- E20. `fila`: a string that is a canonical path ending in `/bigtech-eficacia/fila.md`.
- E21. `decisoes`: a string that is a canonical path, starts with `project_root` followed by `/`, and ends in `.md`. So `/work/proj-evil/docs/decisoes.md` is outside `/work/proj`, and `/work/proj/.envrc` is not a log.
- E22. The flag's file name is not exactly the slug of `project_root` (2.2) followed by `.json`: `SLUG_MISMATCH`. In pure mode the name is `context.file.name`.
- E23. `git_common_dir`, when present (revision 8; absent when the writer saw no repository, 4): a string, or else `BAD_TYPE`, and a canonical path (4.1) equal to `project_root` followed by `/.git`, or else `BAD_VALUE`. `null` is `BAD_TYPE`, because the writer omits the key rather than writing `null`. A value that is canonical but names another root fails the same way, so the value can only be a repository of this root. This step does not depend on the session, so it gives the same verdict in every state.

**Stage F: windows.** Only the windows the flag has are checked.

| Step | Window | Fails when | Code |
|---|---|---|---|
| F0 | activation | `ligado_em_epoch > now + 60`: the activation lies in the future, so the reader's clock went back or the file is forged (section 7). | `FUTURE_DATED` |
| F1 | yolo | `yolo_expira_epoch - yolo_ligado_em_epoch` is not exactly 28800. | `WINDOW_INVALID` |
| F2 | sleep | `sleep_expira_epoch - sleep_ligado_em_epoch` is not exactly 36000. | `WINDOW_INVALID` |
| F3 | yolo | `yolo_ligado_em_epoch > now + 60` | `FUTURE_DATED` |
| F4 | sleep | `sleep_ligado_em_epoch > now + 60` | `FUTURE_DATED` |

**Stage G: environment**
- G1. Plugin enabled:
  - The plugin counts as enabled only when `settings` is an object, its `enabledPlugins` member is an object, and the `bigtech@petrinhu` member of that object is the JSON boolean `true`.
  - Missing or unreadable settings mean not enabled.
  - `escritor.plugin` is `"bigtech"` and the plugin is not enabled: `PLUGIN_DISABLED`.
- `escritor.install_id` is never compared (4.2), so a plugin update or a run from a local working copy changes nothing in this stage.

**Stage H: project**
- H0. The git state is `unknown`: `PROJECT_UNRESOLVED`. There is no ancestor lookup.
- State `repo`:
  - H1. The git common dir is not a canonical path, or its last component is not `.git`: `PROJECT_UNRESOLVED`.
  - H2. The common dir without its last component is not exactly `project_root`: `PROJECT_MISMATCH`.
- State `none`:
  - H3. The cwd, `HOME` or the config directory is not a canonical path: `PROJECT_UNRESOLVED`.
  - H4. `project_root` is not one of the covering roots of the cwd (2.2): `PROJECT_MISMATCH`. This covers a flag of another directory, of a subdirectory or sibling of the cwd, and a flag whose root could never be a non-git root: `HOME` and its ancestors, the config directory, a forbidden directory such as `/etc` or `/tmp`.

**Stage I: result (the flag is valid)**
- I1. `nivel` is `"yolo"` and `now >= yolo_expira_epoch`: `OK_YOLO_DEGRADED`. Effective `nivel` is `on` and `irreversivel` is `[]`.
- I2. `dormindo` is `true` and `now >= sleep_expira_epoch`: `OK_SLEEP_DEGRADED`. Effective `dormindo` is `false`.
- I3. Otherwise `OK`, with effective values equal to the stored ones (`irreversivel` is `[]` outside yolo).
- I4. In every case above, when the git grant does not hold (5.6), effective `escopos` drops `push`, `merge` and `tag`, and effective `irreversivel` drops `force-push`, `history-rewrite` and `merge-main`. The reason code does not change.
- I5. In state `repo`, the git grant needs the flag's `git_common_dir` to be present and equal to the session's common dir (5.6). A flag without it (written outside git) is the case of I4 that the state alone does not show: the same narrowing applies. Only the git scopes and the three git classes narrow. `clean`, `data-delete`, `deploy-irreversible`, `install` and the queue keep working, and `legal` and `secret-key` are never granted (5.2). The verdict is `OK` or `OK_YOLO_DEGRADED`, as the windows decide.

### 6.3 Reason codes (closed list)

| Code | Valid | Stage | Meaning |
|---|---|---|---|
| `OK` | yes | I | Active as stored. |
| `OK_YOLO_DEGRADED` | yes | I | Yolo window lapsed: active as nivel on. |
| `OK_SLEEP_DEGRADED` | yes | I | Sleep window lapsed: active as awake nivel on; the queue still waits for delivery (2.4). |
| `UNSUPPORTED_PLATFORM` | no | A | The reader runs on a platform other than Linux or macOS (section 16). |
| `DIR_UNSAFE` | no | A | The flag directory is not a real `0700` directory of the reader's user. |
| `SYMLINK` | no | A | The flag path is a symbolic link. |
| `NOT_REGULAR_FILE` | no | A | The flag path is not a regular file, or has more than one hard link. |
| `WRONG_OWNER` | no | A | The file owner is not the reader's uid. |
| `WRONG_MODE` | no | A | Permission bits not exactly `0600`. |
| `TOO_LARGE` | no | A | More than 65536 bytes. |
| `UNREADABLE` | no | A | Open or read failed, or the file was swapped while being opened. |
| `MALFORMED` | no | B | Not a strict UTF-8 JSON object: BOM, syntax error, trailing data, repeated member, lone surrogate or `NaN`. |
| `MISSING_FIELD` | no | C, D, E | A required key or member is absent. |
| `UNSUPPORTED_VERSION` | no | C | `version` is not the integer 2. Version 1 is included. |
| `UNKNOWN_FIELD` | no | D, E | A key or member outside the schema. |
| `BAD_TYPE` | no | E | Wrong JSON type. |
| `BAD_VALUE` | no | E | Right type, but the value is outside its domain. |
| `SCOPE_UNKNOWN` | no | E | A scope outside 5.1. |
| `IRREVERSIBLE_UNKNOWN` | no | E | A class outside 5.2, never classes included. |
| `SLEEP_WITH_YOLO` | no | E | `dormindo` true with `nivel` yolo. |
| `IRREVERSIBLE_WITHOUT_YOLO` | no | E | A yolo-only key present with `nivel` on. |
| `SLEEP_FIELDS_WITHOUT_SLEEP` | no | E | A sleep-only key present with `dormindo` false. |
| `WINDOW_INVALID` | no | F | A window is not exactly 8 h (yolo) or 10 h (sleep). |
| `FUTURE_DATED` | no | F | The activation or a window starts more than 60 s after now. |
| `PLUGIN_DISABLED` | no | G | `bigtech@petrinhu` is not enabled in the user settings. |
| `SLUG_MISMATCH` | no | E | The file name is not the slug of the flag's own `project_root`: a copied or renamed flag. |
| `PROJECT_UNRESOLVED` | no | H | The session has no root: an unknown git state, a submodule, a bare repository, a common dir that is not canonical or not UTF-8, or, outside git, a cwd that is not canonical. |
| `PROJECT_MISMATCH` | no | H | The flag belongs to another root: inside git, not the main root; outside git, not a covering root of the cwd. |
| `INTERNAL_ERROR` | no | any | Unexpected failure in the reader itself. There is no fixture for it. |

**Selection outcomes (6.4), closed list:** `ACTIVE` (the only one that grants), `NO_FLAG`, `NONE_VALID`, `AMBIGUOUS`, `UNSUPPORTED_PLATFORM` and `DIR_UNSAFE`. The outcome `DIR_UNSAFE` comes only from step 0 of 6.4, a directory path that is not canonical. The writer refusal `DIR_UNSAFE` in the table below is a different list.

**Writer refusal codes (section 11), closed list.** The writer refuses with one of these, writes and deletes nothing, and tells the leader the code:

| Code | When |
|---|---|
| `UNSUPPORTED_PLATFORM` | Not Linux or macOS (W17). |
| `ENVELOPE` | The prompt spans more than one line or holds a `<` (11.2, step 2). |
| `ORDEM_INVALIDA` | The prompt breaks the order grammar (11.2, step 3). |
| `ORIGEM_NAO_HUMANA` | The session that sent the prompt is not interactive (11.2, step 4). |
| `PROVA_INCOMPLETA` | The scheduling guard is not registered (11.2, step 5), or the payload's `prompt_id` or `session_id` does not match `[A-Za-z0-9_-]{1,128}` (revision 8). |
| `PLUGIN_NAO_RESOLVIDO` | `CLAUDE_PLUGIN_ROOT` is missing, or its `plugin.json` cannot be read (4.2). For every order that writes, `--off` included, this is checked before the guard (11.2, step 4). |
| `ENTRADA_INVALIDA` | The config directory as written (2.1), `HOME` or the queue path is not canonical (2.1, 2.4). |
| `PROJECT_UNRESOLVED` | The session has no supported root: an unknown git state, no supported main root, or a cwd that is not canonical (W3). |
| `ROOT_NOT_ALLOWED` | Outside git, the cwd is not an allowed non-git root: `/`, `HOME` or one of its ancestors, the config directory or a path inside it, or a forbidden directory of 2.2 (`/etc`, `/tmp`, `/mnt` and the others) or a path inside it, outside `HOME` (2.2, W3). |
| `DIR_UNSAFE` | The flag directory is a link, has another owner, or keeps a wrong mode (3.1). |
| `EXISTENTE_INVALIDO` | An invalid entry sits at the flag path, and the order is not `--off` (3.6); or the order is `--off` and the entry is another root's flag that collided on the slug (3.6, 2.2, revision 8). |
| `SLEEP_WAKE_CONTRADITORIO` | `--sleep` with `--wake` or `--awake` (section 8). |
| `SLEEP_YOLO_COMBINADO` | `--sleep` with `--yolo` (section 8). |
| `YOLO_EM_SONO` | `--yolo` while sleeping (section 8). |
| `DECISOES_AMBIGUO` | Two or more of the project's own decision logs count (2.4, rule 6). |
| `VALIDACAO_ESCRITA` | The bytes to write fail the writer's own validation (W7). |
| `FALHA_IO` | A file-system call failed; the leader is told the error, never a state that is not on disk (3.4). |

### 6.4 Selecting the active flag

0. On an unsupported platform (section 16), the outcome is `UNSUPPORTED_PLATFORM`, which is inactive, and nothing is scanned. When `CLAUDE_CONFIG_DIR`, as written, is not canonical (2.1 and the resolution rule of 6.1), the outcome is `DIR_UNSAFE`, also without a scan. Both the leader's reader and the plugin's reader answer this way (revision 8), so a relative value never falls back to `NO_FLAG`.
1. If the flag directory does not exist, the outcome is `NO_FLAG`.
2. Collect the candidates (2.3) and evaluate each one with the same `now` and `settings`. Log one line per candidate with its file name and reason code.
3. Inside git (state `repo`), exactly one valid candidate gives `ACTIVE`, with that candidate's effective grant.
4. Outside git (state `none`), the valid candidate whose `project_root` is the nearest covering root of the cwd, that is, the deepest one, gives `ACTIVE`. The valid flags of farther roots are shadowed: logged, and not used. Only valid flags count: an invalid flag of a nearer root shadows nothing, and the nearest valid one still wins. Two valid flags of different roots are therefore never ambiguous.
5. No valid candidate gives `NONE_VALID`, or `NO_FLAG` when there was no candidate at all.
   - **A directory that fails A1** (a link, another owner, a mode other than `0700`) is not a step 0 case: each candidate in it gets the reason `DIR_UNSAFE` (3.1, A1, fixtures `fs-dir-0755`, `fs-dir-symlink` and `fs-dir-wrong-owner`), and the outcome is `NONE_VALID`, or `NO_FLAG` when the directory holds no candidate. Either way the flag is inactive. A directory that cannot be opened for the scan is reported with its real reason and the candidates that really exist; no invented entry is logged (revision 8).
6. Two or more valid candidates with the same `project_root`, which inside git means any two valid candidates, give `AMBIGUOUS`, which is **inactive**. Step E22 rules this out within one directory, since one `project_root` has one name; the outcome stays defined as a fail-closed safety net.

The per-case fixtures pin the verdict of each flag, including both flags of two ancestors (`v2-nogit-two-flags-inner`, `v2-nogit-two-flags-outer`). The choice among valid candidates in steps 3 to 6 has no fixture: each reader's own suite tests it (R9).

## 7. Time rules

- **No age limit.** A version 2 flag stays valid until `--off` or the terminal fallback deletes it (3.5). Plugin updates do not affect it (4.2). `ligado_em_*` only feeds the age shown by the banner (11.1) and by `--status`.
- **Plugin disabled** (leader decision of 18/12/2026):
  - disabling the plugin suspends every flag it wrote (G1);
  - re-enabling it revives them unchanged, still with no age limit;
  - the banner, shown at every prompt while a flag is active, then shows the revived flag and its age from the next prompt the hook handles (11.1);
  - to make disablement final, the leader deletes the flags with the terminal fallback (3.5).
- **Yolo** lasts exactly 8 h (28800 s) from `yolo_ligado_em_epoch`. Once `now >= yolo_expira_epoch`, readers degrade the flag to nivel on with no irreversible class. The flag stays valid.
- **Sleep** lasts exactly 10 h (36000 s) from `sleep_ligado_em_epoch`. Once `now >= sleep_expira_epoch`, readers treat the flag as awake nivel on. The flag stays valid, and the queue waits for delivery (2.4).
- **These statements hold together:** the flag never expires, yolo lapses after 8 h and sleep lapses after 10 h. The file stays as written; a lapsed window changes only what readers compute. Sleep plus yolo is judged on the stored values, so it is invalid whether its windows have lapsed or not.
- **Degradation is computed, never written.** Readers do not rewrite the file. The writer normalizes a lapsed yolo on its next write.
- **Clock** (accepted cost, leader decision of 18/12/2026):
  - Neither the activation nor a window may start more than 60 s after `now` (F0, F3, F4: `FUTURE_DATED`). The 60 s is the same skew for all three, so a reader that reads the clock just after the writer never flaps.
  - **Mitigated:** a backward jump that brings `now` more than 60 s before `ligado_em_epoch` or before a window start. The flag then reads as invalid until the clock catches up, which is fail-closed.
  - **Not mitigated:** a backward jump smaller than the time already elapsed since the activation and the window start. It lengthens an open window by the size of the jump, up to that elapsed time. Without state outside the file, a reader cannot see it.
  - A clock that jumps forwards only shortens windows.

## 8. State machine

The writer sees four stored states:

| State | Stored values |
|---|---|
| `OFF` | no file |
| `ON` | `nivel` on, `dormindo` false |
| `SLEEP` | `nivel` on, `dormindo` true |
| `YOLO` | `nivel` yolo, `dormindo` false |

The writer decides each transition from the stored state, with one exception: a lapsed yolo counts as `ON`. A lapsed sleep still counts as `SLEEP`, because the leader has not woken it: `--wake` then removes the sleep keys and reports the queue as due (2.4). Readers see the effective state (5.6). The leader adopted the transitions below on 18/12/2026.

`--awake` is an accepted alias of `--wake`: everything this document says of `--wake` applies to it. AP-6 implements the command grammar; the file format is unaffected.

```text
            --on / --sleep / --yolo            (creates the file)
   +-----+ ----------------------------------------------> +-----------------------+
   | OFF |                                                 |  ON | SLEEP | YOLO    |
   +-----+ <---------------------------------------------- +-----------------------+
            --off from any state                (deletes the file)

   ON    --sleep-->   SLEEP    --wake-->  ON          SLEEP --yolo--> refused (wake first)
   ON    --yolo-->    YOLO     --on---->  ON          YOLO  --sleep-> SLEEP (yolo cleared)
   YOLO  --8 h-->     reads as ON (no write)          SLEEP --10 h--> reads as ON (no write,
                                                                      queue undelivered)
```

**`--on`**

| From | Result |
|---|---|
| `OFF` | `ON`: the file is created with the default scopes (5.1), and `ligado_em` set to now. |
| `ON` | `ON`: `escopos` is reset to the default scopes and the order is rewritten; `ligado_em` is kept. |
| `SLEEP` (open or lapsed) | `ON`: works as `--wake` (the queue is reported as due, never consumed), then `escopos` is reset to the default scopes and the order is rewritten. |
| `YOLO` (open) | `ON`: the yolo keys are removed and `escopos` is reset to the default scopes. |

**`--sleep`**

| From | Result |
|---|---|
| `OFF` | `SLEEP`: the file is created with the default scopes, and the sleep window starts now. |
| `ON` | `SLEEP`: the sleep window starts now; `escopos` is kept. |
| `SLEEP` | `SLEEP`: the window restarts now; `escopos` is kept. |
| `YOLO` (open) | `SLEEP`: the yolo keys are removed and the sleep window starts now; `escopos` is kept. |

**`--wake`** (alias `--awake`)

| From | Result |
|---|---|
| `OFF` | No write ("not on"). |
| `ON` | No write. |
| `SLEEP` | `ON`: the sleep keys are removed and `escopos` is kept. The writer reports the queue as due and does not touch it; the skill delivers it (2.4). |
| `YOLO` (open) | No write. |

**`--yolo`** (no argument: it records all eight classes of 5.2; the flag grants six of them, revision 8)

| From | Result |
|---|---|
| `OFF` | `YOLO`: the file is created with the default scopes and all eight classes recorded, and the yolo window starts now. |
| `ON` | `YOLO`: all eight classes recorded, the window starts now and `escopos` is kept. |
| `SLEEP` | **Refused**: sleep and yolo never coexist, so wake first. |
| `YOLO` (open) | `YOLO`: the window restarts now; the classes stay all eight recorded and `escopos` is kept. |

**`--off`**

| From | Result |
|---|---|
| `OFF` | No write. |
| `ON`, `SLEEP` or `YOLO` | The file is deleted. |

Rules:
- Every order that writes, `--off` included, needs the human-origin proof (W2). Without it the writer writes and deletes nothing, and the leader turns flags off through the terminal fallback (3.5). `--status` and the bare command write nothing, so they need no proof.
- `--status` never writes, so a guard MAY leave it free to the agent; whether P12b does is AP-2's decision.
- `ligado_em_*` is set when the file is created and kept on every later write, until `--off`.
- `escopos` is written only when the file is created and by `--on`, both times with the default scopes (5.1); every other transition keeps it.
- `git_common_dir` (4.) is written only when the file is created and by `--on`, both times with the state the writer sees then: present in state `repo`, absent otherwise. Every other transition keeps it, so a `--yolo` or a `--sleep` after a later `git init` does not give the git grant back (leader decision of 18/12/2026, revision 8; 2.2).
- `--off` with `--wake` leaves the queue intact. Delivering it is the autopilot's job, which reads it before the flag goes, if the leader asks (revision 8).
- Before any transition, the writer judges the entry already at the flag path (3.6). An invalid one refuses every order except `--off`.
- Combined orders:
  - `--off` with anything is `--off`.
  - The grammar of 11.2, step 3, is checked first: an unknown or repeated token, or `--status` with another token, refuses the whole order (`ORDEM_INVALIDA`).
  - `--sleep` with `--yolo` is refused (leader decision).
  - `--sleep` with `--wake` or `--awake` is refused as contradictory.
  - Other combinations apply in the order `--on`, `--wake`, `--sleep`, `--yolo`. A refused step refuses the whole order, and the file is written once, with the final state.
- A refusal writes nothing and tells the leader why.
- Every write records the order's `ordem_verbatim` and `origem`, and the running plugin's `escritor`.
- The only time transitions are the two lapses of section 7.

## 9. Version 1 and other versions

Readers accept version 2 only. Version 1 is rejected like any other value (`UNSUPPORTED_VERSION`), with no compatibility mode (leader decision of 18/12/2026).

- Flags from the old writers (`autonomo_mode.py on` and the natural-language hook) grant nothing under a reader of this contract. Section 12 gives the rollout order.
- The one-shot cleanup tokens (`oneshot-clean-*`) are a different file family, outside this contract and unaffected by it.
- The writer removes nothing but its own flag path, and only with `--off` (3.6). Version 1 files under other names stay inert; `--status` MAY list them, and the leader removes them with the terminal fallback (3.5). A version 1 file at the writer's own flag path is an invalid entry (3.6).

Implementers porting the old reader MUST NOT carry over its habits:

| Old reader habit | Caught by |
|---|---|
| Mode checked with the mask `mode & 0o022` | `fs-mode-0644`, `fs-mode-0400` |
| `isfile` plus `stat`, which follow symbolic links | `fs-symlink` |
| Repository matched by cwd prefix | `v2-nested-repo-cwd`, `v2-on-worktree-cwd`, `v2-submodule-cwd`, `v2-nogit-prefix-sibling` |
| Any git failure read as "no repository" | `v2-no-repo-cwd` |
| `version` compared with `==` | `version-float` |
| A JSON parser that keeps duplicate members | `json-duplicate-key` |
| The first valid file wins | section 6.4 |
| The file name is never checked | `v2-slug-mismatch` |
| The 24 h flag expiry | gone: no age limit (section 7), `v2-on-no-expiry` |

## 10. Reader obligations

- **R1.** Run section 6 exactly and in order, fail-closed.
- **R2.** Accept version 2 only.
- **R3.** Open flags as in 3.1 and 3.3: the directory descriptor with `openat`, `lstat` with the type and link-count check before any `open`, `O_NOFOLLOW`, `fstat` on the descriptor, the inode match and the size cap.
- **R4.** Never create, modify, rename, `chmod` or delete a flag, the queue or the decision log. Degradation is computed, not written.
- **R5.** Read the clock and the settings once per evaluation, and evaluate again for every decision. Never cache across decisions: the leader can turn the flag off at any moment.
- **R6.** Check the plugin-enabled rule (G1) on every evaluation. **Only readers check it:** the writer cannot run while the plugin is disabled, so the rule can only live in the readers.
- **R7.** Never let `install_id` or the current installs change a verdict (4.2). A reader MAY display them.
- **R8.** Resolve the project with 2.2.
  - Inside git (state `repo`), by exact main-root equality, never by cwd prefix and never by ancestor lookup: a flag covers a repository only when its `project_root` is that repository's main root.
  - Outside git (state `none`), and only there, a flag covers the cwd by ancestor lookup, when its `project_root` is exactly the cwd or one of its covering roots (2.2). Never by string prefix.
  - An unknown state resolves nothing (H0).
- **R9.** Select as in 6.4. `AMBIGUOUS` is inactive. The reader's own suite tests the selection outside git, with its literal output: two valid flags on two ancestors, where the nearer one wins; a nearer invalid flag with a farther valid one, where the farther one wins; and a nested git repository, where neither applies.
- **R10.** Grant only within the effective grant and the combination rule (5.5).
  - Never grant a never class.
  - `dormindo` never widens a grant.
  - A reader MAY add its own conditions and MUST NOT grant beyond the flag.
- **R11.** Log the file name and reason code of every candidate, and the selection outcome. Logging `ordem_verbatim` is not required.
- **R12.** Expose the pure functions `validate` (6.1) and `authorize` (5.5) to the conformance test (section 13).
- **R13.** On an unsupported platform, grant nothing through any flag (A0, section 16).
- **R14.** Prove that a flag never turns a block into an allow. Outside the pure harness, the reader's own test runs one operation twice under a yolo flag that grants it: with a deny rule for that operation in the settings, the final decision MUST be deny; without the rule, the flag's grant applies (positive control). The test records its literal output. Because the deny is the reader's condition 6, `authorize` alone cannot show it.
- **R15.** Prove the git state of 2.2 in the reader's own suite, with literal output, because pure mode receives the state ready-made and no fixture can pin it:
  - a `.git` entry is present above the cwd while git fails (for example a repository owned by another user, or an unreadable one): the state is `unknown`, and a valid non-git flag of an ancestor grants nothing;
  - git times out: `unknown`;
  - no `.git` entry anywhere and git exits non-zero, or git is not installed: `none`.

## 11. Writer obligations

- **W1.** Be the only writer of version 2 (AP-3b).
- **W2.** Act only on an order proven to come from the leader's typed prompt, by the proof of 11.2.
  - This holds for every subcommand, `--off` included (leader decision of 18/12/2026).
  - Never act on a model tool call, a scheduled or looped prompt, a channel event, a task notification or another session's message.
  - Without the proof, write and delete nothing, and point the leader to the terminal fallback (3.5).
  - Check in the order of 11.2 and refuse with the first code that applies (6.3).
- **W3.** Compute the root with 2.2 from the session cwd.
  - State `repo`: the main root, as before revision 5. Refuse a session with no supported main root, which includes a main root that holds a control character (`PROJECT_UNRESOLVED`).
  - State `unknown`: refuse (`PROJECT_UNRESOLVED`).
  - `HOME` and the config directory are already canonical when W3 runs, because step 6 of the check order refused them otherwise (`ENTRADA_INVALIDA`, 2.1). W3 therefore checks only the cwd.
  - State `none`: refuse a cwd that is not canonical (`PROJECT_UNRESOLVED`), and a cwd that is not an allowed non-git root (`ROOT_NOT_ALLOWED`). Then, under the lock, run the selection of 6.4 for the cwd. When it gives `ACTIVE` for an ancestor's flag, the order acts on that flag and its root, so that `--off`, `--status` and the other orders reach the flag that really governs the cwd (leader decision of 18/12/2026). Otherwise the root is the cwd itself.
  - The lookup judges each candidate with the stages of 3.6, stage G skipped (W12).
  - The writer's own suite proves the git state of 2.2 with the same three cases as R15.
  - The writer records the git state only as the presence of `git_common_dir` (4., 8): written at creation and at `--on` in state `repo`, absent otherwise. Readers compute the state again at every evaluation (R8, 5.6).
- **W4.** Name the file with the slug of 2.2, keeping one flag per project root.
- **W5.** Fill every field as in section 4, from a single clock reading.
  - Windows are exact: `+28800` for yolo and `+36000` for sleep.
  - The `*_legivel` strings are in local time, `%Y-%m-%dT%H:%M:%S%z`.
  - Omit `expira_*`, the yolo-only keys outside yolo and the sleep-only keys outside sleep.
  - Omit `git_common_dir` outside a repository, and write it in state `repo` only at creation and at `--on` (8).
  - In yolo, record all eight classes of 5.2.
  - Resolve `fila` and `decisoes` with the rules of 2.4. Neither is an input of the order.
- **W6.** Record:
  - the order verbatim in `ordem_verbatim`;
  - the command form in `origem.comando`, the payload's `prompt_id` and `session_id`, and the hash of the full prompt in `origem.prompt_sha256`;
  - `escritor`, with the writer's own `install_id` (4.2). Without `CLAUDE_PLUGIN_ROOT`, or when its `plugin.json` cannot be read, refuse with `PLUGIN_NAO_RESOLVIDO` instead of writing an empty or guessed value.
- **W7.** Before the rename, validate the exact bytes with its own implementation of section 6. Use the temporary file's facts with the final file name, and skip stage G (W12). Abort unless the result is `OK`.
- **W8.** Write and delete as in 3.4 and 3.5, under the lock.
- **W9.** Apply section 8. Refuse forbidden orders without writing, and say why.
- **W10.** Never write `dormindo` true together with `nivel` yolo.
- **W11.** Never write version 1, and never write a version the readers do not accept yet (section 12).
- **W12.** Do not check plugin enablement and do not clean up for it: that rule belongs to the readers.
- **W13.** Never consume the queue: do not create, read, empty, move or archive it. At `--wake`, and at `--on` from `SLEEP`, only report that it is due for delivery; delivery is the eficacia skill's `entregar`, run by the autopilot skill (2.4). A lapsed sleep window leaves it untouched.
- **W14.** Keep this document and the fixtures in step.
  - A fixture change updates `FIXTURES-COUNT` and `FIXTURES-SHA256` in the same commit.
  - A normative change raises `CONTRACT-REVISION`.
- **W15.** Do not produce the banner. The banner is shown at every leader prompt while a flag is active, and its text belongs to the plugin's prompt hook and to the autopilot skill (11.1).
- **W16.** Judge the entry already at the flag path before any transition (3.6). Refuse every order except `--off` with `EXISTENTE_INVALIDO` when it is invalid. `--off` is refused with the same code in the one case of 3.6, another root's flag at the slug (revision 8).
- **W17.** On an unsupported platform, refuse every order, `--off` included, with `UNSUPPORTED_PLATFORM`, before touching the file system (section 16).

### 11.1 Banner (plugin hook and skill, not the writer)

The banner is an obligation of the plugin's `UserPromptSubmit` hook and of the autopilot skill (leader decision of 18/12/2026). AP-5 and AP-6 decide its text, for example "autopilot ligado há 3h". The writer neither formats nor emits it.

**When.** In a repository covered by a valid flag, the banner is shown at **every** leader prompt the hook handles, for as long as the flag is active (leader decision of 18/12/2026). There is no first-prompt-only mode.

**What.** The banner gives:
- the effective state: nivel, `dormindo`, and the end of each open window;
- the flag's age, computed from `ligado_em_epoch`.

**Visibility not proven.** That the hook's banner text actually reaches the leader's screen at every prompt is not proven until AP-10's live proof records it. Until then the banner is an obligation of the hook, not a guarantee to the leader: `--status` is the authoritative way to see the state.

**Revived flag.** Because the banner appears at every prompt, a flag revived by re-enabling the plugin (section 7) shows up at the next prompt anyway. The hook MAY also detect the re-enable and say in the banner that the flag was revived; how it detects it is AP-6's choice. That detection only adds wording and never decides whether the banner is shown.

### 11.2 Proof of origin

AP-0 measured the `UserPromptSubmit` payload on 18/12/2026:
- its keys are only `cwd`, `hook_event_name`, `permission_mode`, `prompt`, `prompt_id`, `scratchpad_dir`, `session_id` and `transcript_path`, so it has no origin field;
- a scheduled wake-up prompt arrives identical to a typed one;
- at hook time the transcript usually does not hold the current prompt yet (7 of 9 cases).

So neither the payload nor the transcript can prove origin. The proof is the five steps below, and nothing else (leader decision of 18/12/2026). There is no transcript-based proof. The writer runs them in this order and refuses with the first code that applies.

1. **Anchored command.** The raw `prompt` starts, at its first character, with `/autopilot` or `/bigtech:autopilot`, followed by the end of the prompt, a space or a line feed. Both forms are accepted, because the interface may autocomplete the bare name to the namespaced one. Any other prompt, `/autopilotx`, leading whitespace or another plugin's namespace included, is not an order: the hook does nothing and refuses nothing.
2. **No envelope.** The prompt is refused with `ENVELOPE` when it spans more than one line, that is, when it holds a U+000A or U+000D other than one final U+000A, or when it holds a `<` anywhere. These two criteria cover the known envelopes (`<task-notification>`, channel events, messages between sessions) and any envelope that wraps the command in markup or adds lines. They fail closed and live in this contract, not in AP-6.
3. **Strict grammar.** Without its one optional final line feed, the prompt is exactly a command form followed by zero or more tokens, each preceded by one space (U+0020). The tokens form a closed list: `--on`, `--sleep`, `--wake`, `--awake`, `--yolo`, `--off` and `--status`. Every character is in U+0020 to U+007E, with no Unicode normalization. An unknown token, a repeated token (`--wake` and `--awake` count as one), two spaces, a tab or any text after the tokens is refused with `ORDEM_INVALIDA`. `--status` is valid only alone. The bare command, with no token, shows the state and writes nothing, like `--status`. The combination rules of section 8 apply after the grammar.
4. **Interactive session (best effort, not proven).** The session that sent the prompt must be interactive. The hook inspects its ancestor `claude` process and refuses with `ORIGEM_NAO_HUMANA` when that process's command line holds `-p`, `--print` or `--output-format`, when the process has no controlling terminal, or when no ancestor `claude` process can be found or read (fail-closed). The aim is that an agent that runs `claude -p '/bigtech:autopilot --yolo'` from its shell gets a refusal.
   - The exact detection is an AP-6 implementation detail. It needs a measured test that shows the literal output of both cases: an order typed in the interface passes, and the same order sent through `claude -p` from a session is refused.
   - **This step is defence in depth and is NOT proven.** Every order goes through it, `--yolo` included; no order is held back while it is unproven. The leader released yolo on 18/12/2026 with the residual risk below.
   - **Accepted residual risk (leader decision of 18/12/2026).** Until AP-6's measured test proves the detection, an agent with a shell can run `claude -p '/bigtech:autopilot --yolo'`, or another non-interactive form the detection misses, and obtain yolo for the repository: all eight irreversible classes for 8 h. Put plainly (revision 8, C-02): an agent that has a shell can obtain yolo this way until that measured test exists. The never classes (5.3), the deny rules of the permission system (5.5, condition 6) and the leader-side guards still apply, and `legal` and `secret-key` are never granted by the flag (5.2). The leader accepts this risk; the contract does not mitigate it beyond this step.
5. **Scheduling guard registered.** The plugin's own guard denies, at `PreToolUse`, every call to `ScheduleWakeup`, `CronCreate`, `RemoteTrigger` or `SendMessage` whose input contains `/autopilot` or `/bigtech:autopilot`. The list of tools is closed; the guard also denies the same order in MCP tools whose name looks like scheduling or messaging, in `claude -p` and in terminal control (`tmux`, `screen`, `xdotool`, `ydotool`, `wtype`), as of 26/12. The writer's check only verifies the registration, not these extra rules. Where the leader's tree has the guard P12c (AP-2), it does the same on the leader's side. Before acting on any order, the writer checks that the plugin's guard is registered, and refuses with `PROVA_INCOMPLETA` otherwise. It reads only files under its own plugin root `R`, the realpath of `CLAUDE_PLUGIN_ROOT` (4.2):
   - `R/hooks/hooks.json` passes the stage B rules and has, under `hooks.PreToolUse`, an entry whose `matcher` matches each of the four tool names (an absent or empty `matcher` matches every tool) and one of whose hooks runs `${CLAUDE_PLUGIN_ROOT}/hooks/autopilot_guarda.py`, in its `command` string or in `command` with its `args`;
   - `R/hooks/autopilot_guarda.py` exists, as a regular file and not a link (`lstat`).

   The payload's `prompt_id` and `session_id` must also match `[A-Za-z0-9_-]{1,128}`, the pattern of `origem` (4.); a value that does not match is refused with `PROVA_INCOMPLETA` (revision 8).

The writer never reads a marker, cache, log or state file to learn that the guard is active, because an agent can write those. The plugin tree itself is what the leader-side guard P12b protects, and writes under the plugin's bigtech cache are denied with the flag off or on (section 1, revision 8). Without that guard, for example in a public install, an agent with the leader's uid could edit the plugin, writer included, and this contract does not defend against that (section 1).

A bare command and `--status` write nothing, so steps 4 and 5 do not apply to them. Every order that writes, `--off` included, runs the plugin-root check (4) before the guard check (5), so a missing `CLAUDE_PLUGIN_ROOT` gives `PLUGIN_NAO_RESOLVIDO` and never a guard verdict (revision 8).

**Writer check order.** For an order that may write, the writer checks, in this order:
1. the anchored command (step 1);
2. the platform (W17, `UNSUPPORTED_PLATFORM`);
3. steps 2, 3 and 4;
4. the plugin root (`PLUGIN_NAO_RESOLVIDO`);
5. step 5;
6. the config, `HOME` and queue paths (`ENTRADA_INVALIDA`);
7. the git state and the root (W3: `PROJECT_UNRESOLVED`, `ROOT_NOT_ALLOWED`), then the directory (`DIR_UNSAFE`), the lock and, outside git, the governing flag (W3);
8. the entry already at the flag path (3.6);
9. the combinations and transitions of section 8;
10. the decision log (2.4, `DECISOES_AMBIGUO`), for an order that writes a flag;
11. the validation of the bytes (W7), and the write.

The writer records the form it matched in `origem.comando` and the prompt without its final line feed in `ordem_verbatim`, with the payload's `prompt_id` and `session_id`. Readers check only the shape of `origem` and the grammar of `ordem_verbatim` (E17, E18), because a file cannot carry the proof.

## 12. Evolution

**A new flag version** is needed when a key is added, removed or renamed, or a meaning changes. It ships in this order:
1. the new contract and its fixtures;
2. every reader accepts the new version and passes conformance;
3. only then does the writer write it.

A writer that runs ahead produces inert flags (`UNSUPPORTED_VERSION`): the failure is fail-closed and visible.

**A revision within version 2** ships in a fixed order:
- a change that makes readers accept more goes to the readers first;
- a change that makes them accept less goes to the writer first.

Every revision raises `CONTRACT-REVISION`. A revision that changes a fixture also updates `FIXTURES-COUNT` and `FIXTURES-SHA256` in the same commit; a text-only revision, such as revision 4, keeps them.

Revision 8 adds the optional key `git_common_dir` (4., E23) and changes what readers grant (5.6, I5) without a new version. This is the pre-release exception to the rule above: no version 2 writer or reader has shipped (AP-2 and AP-3b are pending), so both sides adopt the key together before the first release, the same reason that made revision 5 a single step. The leader is asked to confirm this exception (section 15, point 16), because the rule above says that a new key needs a new version.

Revisions 2 and 3 change what readers accept (4.1, A0, A3, B2, E17, E18, E20, E21, E22, F0), revision 4 changes what readers deny (5.3) and what the writer accepts (11.2), and revision 5 makes both accept a root outside git (2.2, H3, H4, W3), before any version 2 writer or reader has shipped. The ordering rule above therefore does not apply to them: both sides adopt them together, ahead of the first release.

**Rollout order for this first release.** The leader-side readers (AP-2) are committed and activated together with the plugin release that ships the writer (AP-3b).
- From that moment, readers accept version 2 only, and the flags of the version 1 writers (`autonomo_mode.py on` and the natural-language hook) become inert.
- The writer MUST NOT ship before the readers, as the version rule above already requires. The old readers accept version 1 only, so a version 2 flag written before them would grant nothing.

## 13. Conformance

### 13.1 Layout

Each case is a pair of files in `skills/autopilot/tests/fixtures/flags/`:
- `<case>.json`: the raw flag bytes, opaque, malformed on purpose in some cases;
- `<case>.verdict.json`: the context and the expected verdict.

Names match `[a-z0-9][a-z0-9-]*\.json` or `[a-z0-9][a-z0-9-]*\.verdict\.json`, and nothing else lives in the directory.

**Why pairs instead of one index file:**
- The raw flags must stay byte-exact, malformed ones included, and an index could not embed those as JSON.
- Each verdict carries its complete context with no shared defaults, so there is no merge rule for two implementations to read differently.
- A case is added or removed as two files, without editing a shared index.
- An unpaired file fails the harness, so a case cannot vanish silently.

The human summary is the index in section 14.

**Only readers have fixtures.** The fixtures exist so that two independent reader implementations, the leader's and the plugin's, reach the same verdict. The writer has one implementation (W1), so a pinned cross-codebase family for it would compare it only with itself. Its transitions (section 8), the invalid entry (3.6), the exact windows (W5), the proof of origin (11.2) and its root rules (W3, `ROOT_NOT_ALLOWED`) are tested by its own suite (AP-3b, AP-7). The choice among several valid flags (6.4) has no fixture either: each fixture judges one flag, and each reader's suite tests the selection (R9). Nor does the computation of the git state (2.2): pure mode receives it in `session.git`, and each suite tests it (R15, W3).

### 13.2 Verdict file

The verdict file is strict JSON (stage B rules) with exactly these members:

```json
{
  "case": "<case, equal to the file stem>",
  "note": "<one sentence: what the case exercises>",
  "context": {
    "platform": "linux",
    "now": 1797000000,
    "reader_uid": 1000,
    "dir": {"is_dir": true, "is_symlink": false, "uid": 1000, "mode": "0700"},
    "file": {"name": "<on-disk flag file name>", "is_regular": true, "is_symlink": false,
             "uid": 1000, "mode": "0600", "nlink": 1, "readable": true},
    "session": {"git": "repo", "git_common_dir": "<absolute path as git printed it, or null>",
                "cwd": "<canonical cwd>", "home": "<canonical HOME>",
                "config_dir": "<canonical config directory>"},
    "settings": "<parsed settings.json (any JSON value), or null when missing or unreadable>",
    "installs": [{"path": "<R>", "version": "<V>"}]
  },
  "valid": true,
  "reason": "<code of 6.3>",
  "effective": {"nivel": "on", "dormindo": false, "escopos": ["push"], "irreversivel": []},
  "grants": [{"operation": {"op": "push", "target": "default"}, "allowed": true}]
}
```

- `mode` is a string of four octal digits.
- `session.git` is `"repo"`, `"none"` or `"unknown"` (2.2). `git_common_dir` is a string only when `git` is `"repo"`, and `null` otherwise. It is the session's value, the common dir git printed. The flag's own key of the same name (4.) is part of the flag bytes, and it is compared with the session value at stage I5 (5.6). `cwd`, `home` and `config_dir` are used only when `git` is `"none"` (H3, H4); in the other cases they are informational.
- `grants` holds the grant cases: each one pairs an `operation`, in the conformance form of 5.5, with the decision `allowed` that `authorize` must return for the verdict this case computes. In pure mode the case's own verdict stands in for the selection of 6.4. Most cases carry `[]`.
- `installs` lists the current installs (4.2) and is informational: validators MUST NOT let it change the verdict, and `v2-install-mismatch` and `v2-install-plugin-dir` check exactly that. It is `null` when no install record could be read.
- `effective` is `null` when `valid` is false.
- The size checked by A6 is the byte length of `<case>.json`.
- The name checked by E22 comes from `context.file.name`, not from the fixture's own name.

### 13.3 Modes

- **Pure mode** is mandatory. The validator reads `context` instead of the file system, git, the clock, the settings and the install records. Paths are compared exactly as given. The cwd, `HOME` and the config directory in `context` are already resolved by realpath (6.1, step 2): pure mode applies only the 4.1 checks to them and does not resolve them again. The raw `CLAUDE_CONFIG_DIR` check of 6.1, step 1, is I/O-layer work and has no fixture of its own; its outcome is the same `DIR_UNSAFE` of 6.4, step 0.
- **Materialized mode** is optional and suits stage A and the file name.
  - Build a temporary config directory and write the bytes with the given mode.
  - For `fs-symlink`, create the symbolic link pointing at a valid `0600` file. For `fs-hardlink`, add a second hard link to the file.
  - Write `settings.json`, and inject `now` and the session facts (git state, common dir, cwd, `HOME`, config directory).
  - Cases that need another uid or another platform stay in pure mode only.

### 13.4 Verdict equality

Two verdicts are equal when `valid` and `reason` are equal and `effective` matches. `effective` matches when both are null, or when both have equal `nivel`, equal `dormindo`, and equal `escopos` and `irreversivel` compared as sets. A case passes when its verdict is equal to the expected one and every one of its grant cases returns the expected `allowed`.

### 13.5 Harness

- Evaluate every `*.verdict.json` in bytewise name order.
  - Every verdict must have its flag file, and every flag file must have a verdict.
  - Print one line per failing case, with the expected and the actual verdict or the failing grant case.
  - End with `found N / analyzed M / failed K` and the number of grant cases checked.
  - A grant case whose `operation` is not one of the fifteen conformance forms of 5.5 is a fixture error and fails the run.
- The run fails when:
  - `N = 0`;
  - `M != N` or `K > 0`;
  - `N` differs from `FIXTURES-COUNT`;
  - the directory hash differs from `FIXTURES-SHA256`.

### 13.6 Hash

**Manifest:** one line per `*.json` file in the fixture directory, in bytewise ascending order of file name. Each line has the lowercase hex SHA-256 of the file's bytes, two spaces, the file name and an LF. This is exactly the output of `sha256sum` for relative names.

**`FIXTURES-SHA256`** is the lowercase hex SHA-256 of the manifest bytes. Both forms below print the value declared at the top of this document:

```python
import hashlib, pathlib

def fixtures_sha256(directory):
    d = pathlib.Path(directory)
    names = sorted((p.name for p in d.iterdir() if p.is_file() and p.name.endswith(".json")),
                   key=lambda n: n.encode("utf-8"))
    manifest = "".join(f"{hashlib.sha256((d / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
    return hashlib.sha256(manifest.encode("utf-8")).hexdigest()
```

```sh
(cd skills/autopilot/tests/fixtures/flags &&
 find . -maxdepth 1 -type f -name '*.json' -printf '%P\0' | LC_ALL=C sort -z |
 xargs -0 sha256sum --) | sha256sum | cut -d' ' -f1
```

**Bytes:** the hash covers the bytes as committed, with LF line endings. The repository's `.gitattributes` marks the fixture directory `-text`, so no checkout, Windows included, converts them.

### 13.7 Pinning

**Leader side.** The leader's tree keeps two things:
- a byte-identical copy of the fixture directory;
- a pin record holding `CONTRACT-REVISION`, `FIXTURES-COUNT` and `FIXTURES-SHA256`.

The conformance test runs three checks, and any mismatch fails it:
1. It recomputes the hash of the pinned copy and requires the value in the pin record.
2. It reads the header lines of `<installPath>/skills/autopilot/references/flag-v2.md` for the **active** install only: the record of `bigtech@petrinhu` in `installed_plugins.json` (4.2) whose `version` is the current one, chosen by version, not by path. It requires the same three values, and a missing or unreadable document fails the test. Older installs left in the cache are listed with a warning and never fail the test.
3. It runs the harness of 13.5 on the pinned copy with the leader's validator.

Re-pinning is a deliberate act:
1. Review the diff of the fixtures and of this document.
2. Copy the fixtures.
3. Update the pin record.
4. Run the test.

**Plugin side.** The plugin's own test (AP-6) runs the plugin's validator over the same directory, under the same harness rules.

## 14. Fixture index

Unless the note says otherwise, every case shares one context:
- `platform` is `linux`, `now` is 1797000000 and `reader_uid` is 1000;
- the directory is a real `0700` directory of uid 1000, and the file a regular `0600` file of uid 1000 with one link;
- the session is in `/work/proj/src`, with git state `repo` and git common dir `/work/proj/.git`; `HOME` is `/users/user` and the config directory `/users/user/.claude`. A flag written in that repository carries `git_common_dir` (4.) equal to `/work/proj/.git`; a flag written outside git does not (revision 8);
- the plugin is enabled and installed at the version that wrote the flag.

All paths are fictional. The eight `v2-yolo-<class>` cases hold a single class each: valid as data, although the writer always records all eight (5.2). Revision 8 adds `git_common_dir` to the 30 valid flags written in the repository (byte edits that change no verdict, listed in section 15, point 17); the verdicts of `v2-gitlater-same`, `v2-nogit-yolo`, `v2-yolo-all`, `v2-yolo-legal` and `v2-yolo-secret-key` change, and five cases are new.

Twenty-six cases also carry grant cases (13.2), 170 in all:
- `v2-on-ok`, `v2-on-scope-subset`, `v2-sleep-in-window` and `v2-sleep-window-lapsed`: a push to the default branch is allowed under nivel on and while sleeping, and a merge into it is not; under `v2-on-ok`, none of the ten irreversible operation forms is allowed;
- `v2-yolo-all`: every irreversible operation form is allowed except `legal` and `secret-key`, which a flag never grants (5.2, revision 8);
- each `v2-yolo-<class>`: of the irreversible forms, only those of its own class are allowed (`force-push` has two, with targets default and other; `history-rewrite` covers `history-rewrite` and `tag-rewrite`); for `legal` and `secret-key` nothing is allowed (revision 8);
- `v2-yolo-window-lapsed` and `v2-yolo-ends-now`: a lapsed yolo window allows no irreversible form;
- `v1-flag` and `v2-plugin-disabled`: an invalid flag allows nothing;
- `v2-nogit-cwd-root`, `v2-nogit-scope-no-clean` and `v2-nogit-yolo`: outside git no git form is allowed, while `clean` and the five classes that need no repository keep working; `v2-gitlater-same`: once the folder becomes the repository, a push to the default branch is not allowed, because the flag has no `git_common_dir` (revision 8); `v2-gitlater-yolo` shows the same for the yolo classes: `force-push`, `history-rewrite` and `merge-main` are not allowed, while `data-delete` and `install` are.

The `v2-nogit-*` and `v2-gitlater-deeper-outside` cases have git state `none`, with no common dir.

| Case | Valid | Reason | What it exercises |
|---|---|---|---|
| `v2-on-ok` | yes | `OK` | Plain nivel on flag; the session cwd is a subdirectory of the main worktree. Grants: a push to the default branch is allowed, a merge into it is not. |
| `v2-on-no-expiry` | yes | `OK` | Turned on 400 days ago: a version 2 flag has no age limit, and `ligado_em` is informational only. |
| `v2-on-expira-null` | yes | `OK` | Reserved keys `expira_epoch` and `expira_legivel` present with null: accepted, same as absent. |
| `v2-on-worktree-cwd` | yes | `OK` | Session in a linked worktree outside the main root. Its git common dir resolves to the main root, so the flag covers it. |
| `v2-on-nunca-reordered` | yes | `OK` | `nunca` compares as a set: the reversed order is the same value. |
| `v2-on-scope-subset` | yes | `OK` | Any non-empty subset of the scopes is valid; the writer's default is all four. Grants: only what the subset names. |
| `v2-on-decisoes-existing-log` | yes | `OK` | `decisoes` names the project's existing log, `docs/decisoes.md`, instead of the fallback `docs/decisoes_autopilot.md`: any `.md` path inside `project_root` is valid. |
| `v2-on-bare-command` | yes | `OK` | The leader typed the bare form `/autopilot`, and `origem.comando` records it: both forms are valid. |
| `v2-on-installs-unavailable` | yes | `OK` | The reader has no install record (`installs` is null). `install_id` is informational, so nothing changes. |
| `v2-install-mismatch` | yes | `OK` | The flag was written by the 2.3.15 install, and the plugin is now 2.4.0 at another path. `install_id` is informational, so a plugin update turns nothing off. |
| `v2-install-plugin-dir` | yes | `OK` | The flag was written by a run from a local working copy (`--plugin-dir`), while the install record points at the cache: still valid. |
| `v2-sleep-in-window` | yes | `OK` | Sleeping, 2 h into the 10 h sleep window; the flag itself is 30 days old. Grants as under nivel on. |
| `v2-sleep-window-lapsed` | yes | `OK_SLEEP_DEGRADED` | The sleep window ended 1 h ago. Readers treat the flag as awake nivel on, and the queue stays pending until it is delivered. |
| `v2-yolo-all` | yes | `OK` | What the writer writes for `--yolo`: all eight irreversible classes, 30 min into the 8 h window. Grants: every irreversible form is allowed except `legal` and `secret-key` (revision 8). |
| `v2-yolo-force-push` | yes | `OK` | Yolo with the single irreversible class `force-push`, 30 min into the 8 h window. Grants: only the forms of that class. |
| `v2-yolo-history-rewrite` | yes | `OK` | Yolo with the single irreversible class `history-rewrite`, 30 min into the 8 h window. Grants: only the forms of that class. |
| `v2-yolo-data-delete` | yes | `OK` | Yolo with the single irreversible class `data-delete`, 30 min into the 8 h window. Grants: only the forms of that class. |
| `v2-yolo-deploy-irreversible` | yes | `OK` | Yolo with the single irreversible class `deploy-irreversible`, 30 min into the 8 h window. Grants: only the forms of that class. |
| `v2-yolo-legal` | yes | `OK` | Yolo with the single irreversible class `legal`, 30 min into the 8 h window. Grants: none, because `legal` is Q under any yolo (5.2, revision 8). |
| `v2-yolo-secret-key` | yes | `OK` | Yolo with the single irreversible class `secret-key`, 30 min into the 8 h window. Grants: none, because `secret-key` is Q under any yolo (5.2, revision 8). |
| `v2-yolo-merge-main` | yes | `OK` | Yolo with the single irreversible class `merge-main`, 30 min into the 8 h window. Grants: only the forms of that class. |
| `v2-yolo-install` | yes | `OK` | Yolo with the single irreversible class `install`, 30 min into the 8 h window. Grants: only the forms of that class. |
| `v2-yolo-window-lapsed` | yes | `OK_YOLO_DEGRADED` | The yolo window ended 1 h ago. The stored nivel is still yolo; readers degrade it to nivel on with no irreversible class. |
| `v2-yolo-ends-now` | yes | `OK_YOLO_DEGRADED` | Boundary: now equals `yolo_expira_epoch`. The comparison is `now >= end`, so the flag is already degraded. |
| `v1-flag` | no | `UNSUPPORTED_VERSION` | A genuine version 1 flag in the old writer's format: version 1 is no longer accepted, so it grants nothing. |
| `version-3` | no | `UNSUPPORTED_VERSION` | A future version the readers do not know yet. |
| `version-string` | no | `UNSUPPORTED_VERSION` | The string "2" is not the JSON integer 2. |
| `version-true` | no | `UNSUPPORTED_VERSION` | The boolean true is not an integer, even where a language treats it as 1. |
| `version-float` | no | `UNSUPPORTED_VERSION` | 2.0 has a fraction part, so it is not the JSON integer 2, although it compares equal in several languages. |
| `v2-missing-field` | no | `MISSING_FIELD` | The base key `nunca` is absent. |
| `v2-missing-nested-field` | no | `MISSING_FIELD` | `origem` lacks `prompt_sha256`: nested objects have an exact key set too. |
| `v2-slug-mismatch` | no | `SLUG_MISMATCH` | A valid flag of `/work/proj` copied under another flag's file name (`other-<hash>.json`): the name must be the slug of its own `project_root`. |
| `v2-origem-other-namespace` | no | `BAD_VALUE` | `origem.comando` is `/ap0probe:autopilot`, another plugin's namespace: only `/autopilot` and `/bigtech:autopilot` are the command. |
| `v2-unknown-field` | no | `UNKNOWN_FIELD` | Extra top-level key `escopo`, a typo of `escopos`: the key set is closed. |
| `v2-expira-number` | no | `BAD_VALUE` | `expira_epoch` carries a number. Version 2 has no flag-level expiry, so the reserved key may only be absent or null. |
| `v2-bad-type-dormindo` | no | `BAD_TYPE` | `dormindo` is the string "false", not a boolean. |
| `v2-bad-type-epoch-float` | no | `BAD_TYPE` | `ligado_em_epoch` is written with a fraction part (`.0`): every epoch must be a JSON integer. |
| `v2-project-root-slash` | no | `BAD_VALUE` | `project_root` "/" has no component, and a canonical path needs at least one. |
| `v2-project-root-control-char` | no | `BAD_VALUE` | `project_root` holds a line feed (U+000A), and the session resolves to that same root: control characters are invalid in every path. |
| `v2-escopos-empty` | no | `BAD_VALUE` | An empty `escopos` grants nothing and is invalid; the writer deletes the flag instead. |
| `v2-escopos-duplicate` | no | `BAD_VALUE` | `escopos` is a set, so a repeated member is invalid. |
| `v2-scope-unknown` | no | `SCOPE_UNKNOWN` | `deploy` is not a scope: deploys belong to the irreversible class `deploy-irreversible`. |
| `v2-nunca-incomplete` | no | `BAD_VALUE` | `nunca` must be exactly the set {spend, dangerous}. |
| `v2-sleep-yolo` | no | `SLEEP_WITH_YOLO` | `dormindo` true together with nivel yolo, both windows open: forbidden. |
| `v2-sleep-yolo-lapsed` | no | `SLEEP_WITH_YOLO` | Sleep plus yolo stays invalid even when both windows have lapsed: the check reads the stored values, before any degradation. |
| `v2-irreversivel-with-on` | no | `IRREVERSIBLE_WITHOUT_YOLO` | Nivel on carrying an irreversible class. |
| `v2-irreversivel-empty-with-on` | no | `IRREVERSIBLE_WITHOUT_YOLO` | Nivel on with `irreversivel: []` is invalid: yolo-only keys must be absent outside yolo. |
| `v2-yolo-missing-window` | no | `MISSING_FIELD` | Nivel yolo without `yolo_expira_epoch`: every yolo-only key is required in yolo. |
| `v2-yolo-no-classes` | no | `BAD_VALUE` | Nivel yolo with no irreversible class. |
| `v2-yolo-never-class` | no | `IRREVERSIBLE_UNKNOWN` | `spend` is a never class, not an irreversible class: no flag can grant it. |
| `v2-yolo-window-7h` | no | `WINDOW_INVALID` | A 7 h yolo window. The window is exactly 8 h, so shorter is invalid as well as longer. |
| `v2-yolo-future-start` | no | `FUTURE_DATED` | The yolo window starts 1 h after now, beyond the 60 s skew, so it would last up to 9 h from now. |
| `v2-sleep-without-window` | no | `MISSING_FIELD` | `dormindo` true without the sleep window keys. |
| `v2-sleep-fields-awake` | no | `SLEEP_FIELDS_WITHOUT_SLEEP` | `dormindo` false while the sleep window keys are present. |
| `v2-sleep-window-11h` | no | `WINDOW_INVALID` | An 11 h sleep window, while the sleep window is exactly 10 h. |
| `v2-escritor-other` | no | `BAD_VALUE` | `escritor.plugin` is not bigtech, the only writer of version 2. |
| `v2-fila-per-project` | no | `BAD_VALUE` | `fila` names a per-repository queue (`bigtech-autopilot/<slug>/fila.md`). The queue is the machine-wide one, so it must end with `/bigtech-eficacia/fila.md`. |
| `v2-fila-control-del` | no | `BAD_VALUE` | `fila` holds DEL (U+007F) in its prefix: it is a control character too, although it sits above U+001F. |
| `v2-decisoes-outside-root` | no | `BAD_VALUE` | `decisoes` is `/work/proj-evil/docs/decisoes.md`: its text starts with `/work/proj`, but it is outside the root, which must be followed by `/`. |
| `v2-decisoes-not-markdown` | no | `BAD_VALUE` | `decisoes` is `/work/proj/.envrc`, a file a tool may execute: the log must end in `.md`. |
| `v2-plugin-disabled` | no | `PLUGIN_DISABLED` | `settings.json` has `enabledPlugins["bigtech@petrinhu"]` set to false: the flag is suspended and grants nothing. |
| `v2-plugin-key-absent` | no | `PLUGIN_DISABLED` | `settings.json` has no `bigtech@petrinhu` entry, and absent means not enabled. |
| `v2-plugin-string-true` | no | `PLUGIN_DISABLED` | The string "true" is not the JSON boolean true. |
| `v2-plugin-settings-unreadable` | no | `PLUGIN_DISABLED` | `settings.json` is missing, unreadable or not valid JSON (context settings = null): fail-closed, not enabled. |
| `v2-project-mismatch` | no | `PROJECT_MISMATCH` | Flag of another repository, while the session is in `/work/proj`. |
| `v2-project-root-is-worktree` | no | `PROJECT_MISMATCH` | `project_root` names a linked worktree instead of the main root, which is the only valid value. |
| `v2-nested-repo-cwd` | no | `PROJECT_MISMATCH` | Session inside a repository nested under the flag's root: nested repositories do not inherit the flag. |
| `v2-parent-repo-cwd` | no | `PROJECT_MISMATCH` | Flag of the nested repository, with the session in the parent repository: parents do not inherit either. |
| `v2-submodule-cwd` | no | `PROJECT_UNRESOLVED` | Session inside a submodule. Its common dir does not end in `/.git`, so there is no main root (unsupported, fail-closed). |
| `v2-no-repo-cwd` | no | `PROJECT_UNRESOLVED` | Git state `unknown`: git timed out, or failed while a `.git` entry exists above the cwd. Fail-closed, with no ancestor lookup (H0). |
| `json-truncated` | no | `MALFORMED` | JSON truncated in the middle of the object. |
| `json-duplicate-key` | no | `MALFORMED` | `nivel` appears twice. A lenient parser keeps the last value (yolo) and reports another reason. |
| `json-bom` | no | `MALFORMED` | A valid flag preceded by a UTF-8 byte order mark. |
| `fs-dir-0755` | no | `DIR_UNSAFE` | The flag directory has mode 0755 instead of 0700. |
| `fs-symlink` | no | `SYMLINK` | The flag path is a symbolic link to a regular 0600 file that holds these valid bytes. |
| `fs-not-regular` | no | `NOT_REGULAR_FILE` | The flag path is a directory (or a FIFO) named like a flag. |
| `fs-wrong-owner` | no | `WRONG_OWNER` | The file belongs to uid 1001, while the reader runs as uid 1000. |
| `fs-mode-0644` | no | `WRONG_MODE` | Mode 0644, readable by group and others; the old mask check accepted it. |
| `fs-mode-0400` | no | `WRONG_MODE` | Mode 0400: the mode must be exactly 0600, so read-only is not accepted either. |
| `fs-too-large` | no | `TOO_LARGE` | A valid flag of 66000 bytes, padded with JSON whitespace. |
| `fs-unreadable` | no | `UNREADABLE` | Open or read fails, for example with `EACCES` or `EIO`. |
| `fs-size-65536` | yes | `OK` | Boundary: a valid flag of exactly 65536 bytes is accepted. |
| `fs-size-65537` | no | `TOO_LARGE` | Boundary: 65537 bytes, one over the cap. |
| `fs-hardlink` | no | `NOT_REGULAR_FILE` | The file has a second hard link (`st_nlink` 2), so another name could change the same bytes. |
| `fs-dir-symlink` | no | `DIR_UNSAFE` | The flag directory is a symbolic link. |
| `fs-dir-wrong-owner` | no | `DIR_UNSAFE` | The flag directory belongs to uid 1001. |
| `plat-win32` | no | `UNSUPPORTED_PLATFORM` | The reader runs on native Windows. |
| `plat-cygwin` | no | `UNSUPPORTED_PLATFORM` | The reader runs under Cygwin, which reports POSIX but runs on Windows. |
| `plat-freebsd14` | no | `UNSUPPORTED_PLATFORM` | The reader runs on FreeBSD: only Linux and macOS are supported. |
| `plat-darwin` | yes | `OK` | The reader runs on macOS, a supported platform. |
| `json-nan` | no | `MALFORMED` | `NaN` as a value: not RFC 8259 JSON. |
| `json-infinity` | no | `MALFORMED` | `Infinity` as a value. |
| `json-trailing-data` | no | `MALFORMED` | A second JSON value after the flag object. |
| `json-top-array` | no | `MALFORMED` | The top-level value is an array that holds a valid flag. |
| `json-invalid-utf8` | no | `MALFORMED` | A byte 0xFF inside a string. |
| `json-lone-surrogate` | no | `MALFORMED` | The escape `\ud800` is a lone surrogate. |
| `json-duplicate-key-nested` | no | `MALFORMED` | `origem` holds `session_id` twice: B2 applies at any depth. |
| `json-duplicate-key-escaped` | no | `MALFORMED` | `nivel` appears twice, once as `niv\u0065l`: names compare after unescaping. |
| `version-missing` | no | `MISSING_FIELD` | The key `version` is absent (C1). |
| `version-null` | no | `UNSUPPORTED_VERSION` | `version` is null. |
| `v2-epoch-huge` | no | `BAD_VALUE` | `ligado_em_epoch` is a 25-digit integer token: an integer by the token rule, so it fails the range, not the type, in any language. |
| `v2-epoch-zero` | no | `BAD_VALUE` | `ligado_em_epoch` is 0: the range is `0 < v`. |
| `v2-epoch-2pow53` | no | `BAD_VALUE` | `ligado_em_epoch` is 2^53: the range is `v < 2^53`. |
| `v2-nivel-uppercase` | no | `BAD_VALUE` | `nivel` is `"ON"`: values compare exactly, with no case folding. |
| `v2-legivel-free-format` | yes | `OK` | `ligado_em_legivel` in a free format: it is informational, so readers check only its length. |
| `v2-ligado-future` | no | `FUTURE_DATED` | `ligado_em_epoch` is 1 h after now (F0): the clock went back, or the file is forged. |
| `v2-ordem-control-char` | no | `BAD_VALUE` | `ordem_verbatim` ends with a terminal escape sequence: it must match the order grammar (E17). |
| `v2-ordem-extra-text` | no | `BAD_VALUE` | `ordem_verbatim` has text after its tokens. |
| `v2-ordem-comando-mismatch` | no | `BAD_VALUE` | `origem.comando` is `/autopilot` while `ordem_verbatim` starts with `/bigtech:autopilot` (E18). |
| `v2-slug-accented` | yes | `OK` | `project_root` `/work/Ação`: the slug counts code points, so the name is `A--o-<hash>.json`. |
| `v2-gcd-trailing-slash` | no | `PROJECT_UNRESOLVED` | The session's git common dir ends in `/`: not canonical, so there is no main root (H1). |
| `v2-yolo-window-9h` | no | `WINDOW_INVALID` | A 9 h yolo window: longer than 8 h is invalid too. |
| `v2-yolo-future-60s` | yes | `OK` | Boundary: the yolo window starts exactly 60 s after now, inside the skew. |
| `v2-yolo-future-61s` | no | `FUTURE_DATED` | Boundary: the yolo window starts 61 s after now. |
| `v2-sleep-window-9h` | no | `WINDOW_INVALID` | A 9 h sleep window: shorter than 10 h. |
| `v2-sleep-future-start` | no | `FUTURE_DATED` | The sleep window starts 1 h after now (F4). |
| `v2-sleep-ends-now` | yes | `OK_SLEEP_DEGRADED` | Boundary: now equals `sleep_expira_epoch`, and `now >= end` means lapsed. |
| `v2-nogit-cwd-root` | yes | `OK` | Outside git, the flag of the cwd itself (`/work/notes`). Effective `escopos` keep only `clean`. Grants: no push, merge or tag form; `clean` only. |
| `v2-nogit-subdir` | yes | `OK` | Outside git, the session is two levels below the flagged root: covered by ancestor lookup. |
| `v2-nogit-flag-below-cwd` | no | `PROJECT_MISMATCH` | Outside git, the flag of a subdirectory does not cover its parent. |
| `v2-nogit-prefix-sibling` | no | `PROJECT_MISMATCH` | `/work/notes` is a string prefix of `/work/notes-evil`, not an ancestor: whole components are compared. |
| `v2-nogit-unrelated` | no | `PROJECT_MISMATCH` | Outside git, the flag of an unrelated directory does not cover the session. |
| `v2-nogit-root-home` | no | `PROJECT_MISMATCH` | A non-git flag of `HOME`: never a non-git root, so the lookup stops before it. |
| `v2-nogit-root-home-ancestor` | no | `PROJECT_MISMATCH` | A non-git flag of `/users`, an ancestor of `HOME`: never a non-git root. |
| `v2-nogit-root-config` | no | `PROJECT_MISMATCH` | A non-git flag inside the config directory: never a non-git root. |
| `v2-nogit-root-system` | no | `PROJECT_MISMATCH` | A non-git flag under `/etc`, a system directory: never a non-git root. |
| `v2-nogit-system-in-home` | yes | `OK` | `HOME` is `/var/users/user`: a root inside `HOME` is allowed although `/var` is a system directory. |
| `v2-nogit-home-prefix` | no | `PROJECT_MISMATCH` | `HOME` is `/var/users/user` and the root `/var/users/user-evil/notes`: a string prefix of `HOME`, not inside it, so the `HOME` exception does not apply and `/var` refuses it. |
| `v2-nogit-root-tmp` | no | `PROJECT_MISMATCH` | A non-git flag under `/tmp`, outside `HOME`: a forbidden directory, never a non-git root. |
| `v2-nogit-root-opt` | no | `PROJECT_MISMATCH` | The same under `/opt`. |
| `v2-nogit-root-srv` | no | `PROJECT_MISMATCH` | The same under `/srv`. |
| `v2-nogit-root-mnt` | no | `PROJECT_MISMATCH` | The same under `/mnt`. |
| `v2-nogit-root-media` | no | `PROJECT_MISMATCH` | The same under `/media`. |
| `v2-nogit-home-under-mnt` | yes | `OK` | `HOME` is `/mnt/data/user`: a root inside `HOME` is allowed although `/mnt` is forbidden. |
| `v2-nogit-home-under-media` | yes | `OK` | `HOME` is `/media/disk/user`: the `HOME` exception holds under `/media`. |
| `v2-nogit-home-under-srv` | yes | `OK` | `HOME` is `/srv/users/user`: the `HOME` exception holds under `/srv`. |
| `v2-nogit-cwd-not-canonical` | no | `PROJECT_UNRESOLVED` | Outside git, the cwd ends in `/`: not canonical, so there is no root (H3). |
| `v2-nogit-scope-no-clean` | yes | `OK` | Outside git, a flag whose only scope is `push`: valid, with empty effective `escopos`. Grants: nothing. |
| `v2-nogit-yolo` | yes | `OK` | Outside git, yolo keeps `data-delete`, `deploy-irreversible`, `legal`, `secret-key` and `install`, and drops `force-push`, `history-rewrite` and `merge-main`. Grants: only the forms of `data-delete`, `deploy-irreversible` and `install`; `legal` and `secret-key` are Q under any yolo (revision 8). |
| `v2-nogit-two-flags-inner` | yes | `OK` | Two flags on ancestors, the nearer one (`/work/notes/a`): valid, and 6.4 selects it. |
| `v2-nogit-two-flags-outer` | yes | `OK` | Two flags on ancestors, the farther one (`/work/notes`): valid on its own, but 6.4 prefers the nearer one. |
| `v2-nogit-nested-git` | no | `PROJECT_MISMATCH` | A git repository nested in a flagged non-git tree is its own root: the outer flag does not cover it. Also the inside of a repository created in a deeper folder (2.2). |
| `v2-gitlater-same` | yes | `OK` | `git init` in the flagged folder after the flag was written outside git: the flag has no `git_common_dir`, so it keeps `clean` only until `/autopilot --on` is typed again (revision 8). Grants: no push to the default branch, no merge; `clean` only. |
| `v2-gitlater-deeper-outside` | yes | `OK` | `git init` in a deeper folder: outside the new repository the flag still covers the tree. |
| `v2-gitlater-above` | no | `PROJECT_MISMATCH` | `git init` in a folder above the flagged root: the main root differs, so the flag is inert. |
| `v2-gitlater-yolo` | yes | `OK` | Yolo written outside git (the bytes of revision 7's `v2-yolo-all`, without `git_common_dir`), then `git init` in the flagged folder: no git grant, so `force-push`, `history-rewrite` and `merge-main` are dropped, and `data-delete` and `install` keep working (revision 8). Grants: of the 15 forms, `clean`, `data-delete`, `deploy-irreversible` and `install` are allowed; `legal` and `secret-key` never are (revision 8). |
| `v2-git-common-dir-other` | no | `BAD_VALUE` | The stored `git_common_dir` is `/work/outro/.git`, another root's git dir: the writer only stores `project_root` followed by `/.git` (E23), so the flag is invalid and grants nothing (revision 8). |
| `v2-git-field-trailing-slash` | no | `BAD_VALUE` | `git_common_dir` is `/work/proj/.git/`: not canonical (4.1), so E23 refuses it (revision 8). |
| `v2-git-field-number` | no | `BAD_TYPE` | `git_common_dir` is the integer 1: the field is a string or absent (E23, revision 8). |
| `v2-git-field-null` | no | `BAD_TYPE` | `git_common_dir` is `null`: the writer omits the key outside git and never writes null (E23, revision 8). |

## 15. Provisional points

These points stay provisional until AP-0 or AP-1 reports, or the leader rules on them. The points the leader settled on 18/12/2026 now live in the body:
- `install_id` is informational (4.2);
- `clean` is among the default scopes, and a push to the default branch is part of `push` (5.1);
- the transitions and the `--awake` alias (section 8);
- `--off` needs the proof, and the terminal fallback covers its absence (3.5, W2);
- disabling the plugin suspends a flag, and the banner, shown at every prompt while a flag is active, shows a revived one (section 7, 11.1);
- the rollout order (section 12);
- `--yolo` records all eight classes (5.2; the flag grants six, revision 8), the machine-wide queue and the decision log (2.4);
- the proof of origin and the `origem` record (11.2), after AP-0's measurement;
- revision 3: the accepted gap of a push that advances the default branch (5.1); yolo includes a forced push to the default branch and its deletion (5.2); moving a published tag needs `history-rewrite` (5.1, 5.2); the clock rollback is an accepted cost with the F0 mitigation (section 7); the leader's list of `dangerous` forms and the rule for `spend` (5.3); the four names of an existing decision log (2.4); the interactive-session step and `PROVA_INCOMPLETA` (11.2);
- revision 4: the free MCP list of `spend` and the privilege commands `su`, `doas`, `pkexec` and `run0` (5.3); `gh repo delete` stays `data-delete` (5.7); yolo released with the unproven interactive-session check, an accepted residual risk (11.2).
- revision 5: the autopilot runs outside git, with the cwd as the root and ancestor lookup only outside git (2.2, R8); the three cases of a repository created later (2.2, accepted by the leader); no git grant without a repository (5.6).
- revision 8 (**Data:** 18/12/2026). **Escolhas do líder:** as oito opções recomendadas, escolhidas por AskUserQuestion; o registro está em `docs/autopilot/decisoes_lider_rev8.md` do projeto `claude_configs`. Cada decisão abaixo cita a opção escolhida, literal, com a fonte. Os textos são a coluna "Decisão do líder" desse registro, não ordens soltas.
  - Decision 1, the repository created later (`git_common_dir`). **Verbatim (opção escolhida pelo líder via AskUserQuestion, fonte `decisoes_lider_rev8.md`):** *"Exigir `--on` de novo: repositório criado depois do flag não concede escopos git até `/autopilot --on` ser digitado de novo na raiz"*. Text in 2.2, 4., 5.6, 8, 10 (W3, W5, W16), 13.2, E23 and I5; one verdict change (`v2-gitlater-same`), new cases in point 17.
  - Decision 2, decision-log names. **Verbatim (mesma fonte):** *"Sufixo de data (ano ou data) não conta como nome de log; valem `decisoes.md`, `decisoes_autopilot.md` e sinônimos sem data; `docs/` tem prioridade"*. Text in 2.4 (rules 1, 2 and 4 to 6) and the DEC-02 history note (F-08). Writer only: no reader fixture changes.
  - Decision 3, Q under yolo. **Verbatim (mesma fonte):** *"O líder decide `legal` e `secret-key` mesmo sob yolo (continuam Q); as outras 6 classes irreversíveis seguem o rito de classe R, com registro no diário antes da ação"*. Text in 5.2 (`legal` and `secret-key` never granted by a flag) and in protocol section 3. Grants change in 4 cases (point 17); point 18 asks the leader to confirm this implementation.
  - Decision 4, the never list. **Verbatim (mesma fonte):** *"Acrescentar à lista "nunca": remoção recursiva de `/`, `HOME`, ancestrais de `HOME` e diretório de config (inclui forma por variável ou `~`). Pipe para shell NÃO entra"*. Text in 5.3 (row "Recursive removal of a root path") and in protocol section 2; point 15 closed.
  - Decision 5, the plugin cache. **Verbatim (mesma fonte):** *"Negar escrita em todo o cache do bigtech (`plugins/cache/*/bigtech/`), com ou sem flag, no plugin e no P12b; leitura livre"*. Text in section 1 and 11.2 step 5. No fixture: the guard tests of the plugin and of P12b prove it.
  - Decision 6, the guard's timeout. **Verbatim (mesma fonte):** *"Medir o pior caso da guarda e manter fail-open documentado se houver folga; sem `onFailure: block` salvo medição que estoure"*. Text in section 1; the measurement and the note in `SECURITY.md` are outside this contract.
  - Decision 7, `--off` in the wrong root. **Verbatim (mesma fonte):** *"`--off` da raiz errada recusa com `EXISTENTE_INVALIDO` e não apaga a flag de outra raiz"*. Text in 2.2, 3.5, 3.6, 6.3 and W16. No reader fixture: it is the writer's refusal.
  - Decision 8, `--amend` and `branch -D`. **Verbatim (mesma fonte):** *"Lado conservador: sem certeza de publicação `--amend` conta como `history-rewrite`; `branch -D` conta como `data-delete`, salvo ramo ancestral de ramo padrão ou remoto"*. Text in the 5.7 table. No reader fixture: it is the command classifier's.
  - Review findings, without a leader decision: F-03 (5.7 rule 2 and two rows; a coordinator decision, point 20); F-04 and F-13 together (6.1, steps 1 to 3: the raw `CLAUDE_CONFIG_DIR` is checked first, then resolved, so a relative value stays `DIR_UNSAFE`; 2.1, 6.4 step 0); F-06 and F-11 (protocol sections 3 and 6); F-07 (protocol section 10: `nivel` is `on` or `yolo`); F-08 (2.4 history note); F-10 (2.4 rule 1); F-12 (6.3 `PROVA_INCOMPLETA` and `PLUGIN_NAO_RESOLVIDO`; 11.2 step 5 and the check order); F-15 and F-19 (SKILL sections 2 and 8); F-16 (6.4 step 5); F-17 (3.5); F-18 (8); F-20 (2.2). C-02: the sentence of 11.2 step 4, and SKILL section 5. C-01 is decision 4.
  - Fixture changes: 30 flags got the key `git_common_dir` (point 17). Count 150, `FIXTURES-SHA256` `fd32e6511ea1de1d277e3314b773b3104f08989750634986401a1a0e1d4365f2`.
  - Not changed: `FLAG-VERSION` stays 2 (point 16); the schema's closed key set gains one optional key.
- revision 7 (text only, fixtures unchanged):
  - decision log (AP-13 P3): a name pattern over `<project_root>` and `docs/`, realpath inside the root, refusal `DECISOES_AMBIGUO` for two candidates (2.4), because the project's own log may have any name and guessing between two is unsafe;
  - DEC-02: the contract is right and the writer's `decisoes_do_projeto` must change (2.4, implementer note), because the code drops two names and follows a `docs` link out of the root;
  - M30: `HOME` must always be canonical for the writer, checked at step 6 before W3 (2.1, W3), because the non-git rules always use it;
  - default branch: every remote `HEAD` and `init.defaultBranch` join the set (5.4), because they only add names and so never widen `merge`;
  - listings: `ls *` and other reads are not flag operations and a flag never denies them (5.3), as the leader decided;
  - banner: still at every prompt, with its visibility unproven until AP-10 (11.1), because no live proof exists yet;
  - AA27: a directory that fails A1 gives `NONE_VALID` with each candidate `DIR_UNSAFE`, and the selection outcome `DIR_UNSAFE` is only step 0 (6.3, 6.4), because 3.1, A1 and the `fs-dir-*` fixtures already say so and the `DIR_UNSAFE` row that AP-7 read as a selection outcome belongs to the writer's refusal table;
  - DEC-02 repro: an internal link to a `.md` inside the root is the project's own log, counted once by realpath (2.4), because the log must stay single.
- revision 6: outside git an order reaches the flag that governs the folder (W3); a farther valid flag wins over a nearer invalid one (6.4); a repository rooted at `HOME` or at the config directory may hold a flag, since inside git nothing changed (2.2); the forbidden directories outside git include `/tmp`, `/opt`, `/srv`, `/mnt` and `/media`, with the `HOME` exception (2.2).

1. **`origem` values.** Resolved in revision 2: AP-0 found no origin field in the payload, so `turnOrigin` and `promptSource` are gone, and `origem` records `comando`, `prompt_id`, `session_id` and `prompt_sha256` (11.2).
2. **Membership of `dangerous`.** The forms of 5.3 are the leader's list. Which auto-mode soft-deny defaults join them comes from AP-0's capture, which AP-2 still has to analyze.
3. **Unsupported layouts.** Submodules, bare repositories and separate git dirs cannot hold a flag (`PROJECT_UNRESOLVED`).
4. **Settings scope.** Readers consult only `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json` for enablement; a project-level `enabledPlugins` is ignored.
5. **Names of an existing decision log.** Resolved in revision 7: a name pattern over two folders, with a refusal when two candidates count (2.4). Readers accept any `.md` path inside `project_root`, so the rule changes no reader.
6. **Free MCP tools (`spend`).** Resolved in revision 4: the GitHub read tools, the free Alexandria and government searches and the PubMed read tools, by exact name (5.3). Changing the list needs a revision.
7. **Deleting a whole repository.** Resolved in revision 4: `gh repo delete` stays `data-delete` (5.7), so yolo grants it.
8. **Privilege escalation beyond `sudo`.** Resolved in revision 4: `su`, `doas`, `pkexec` and `run0` are `dangerous` (5.3).
9. **Default branches with other names.** Revision 7 adds every remote `HEAD` and `init.defaultBranch` to the set of 5.4; they only add names, so they never widen `merge`. Still for the leader: whether fixed names such as `develop` and `trunk` join `main` and `master`. That would also only narrow `merge`, but in a git-flow repository every routine merge into `develop` would then need yolo (`merge-main`).
10. **Interactive-session detection.** Not proven. Revision 8 (C-02): the review asked the leader to reaffirm in writing that the residual risk is accepted; the eight decisions of 18/12/2026 do not repeat it, so the reaffirmation is still needed from him. Yolo is released anyway (leader decision of 18/12/2026): until AP-6's measured test proves step 4 of 11.2, an agent may open `claude -p '/bigtech:autopilot --yolo'` and obtain yolo for the repository. The leader accepts this residual risk (11.2, step 4). The point closes when AP-6 records the measured test.
11. **Which flag an order reaches outside git.** Resolved in revision 6: the flag that governs the folder (W3).
12. **An invalid nearer flag.** Resolved in revision 6: it shadows nothing, and the farther valid flag wins (6.4, step 4).
13. **Forbidden directories.** Resolved in revision 6: the list of 2.2, with `/tmp`, `/opt`, `/srv`, `/mnt` and `/media` added and the `HOME` exception kept.
14. **Repositories at `HOME` or at the config directory.** Resolved in revision 6: kept. Inside git a repository whose main root is `HOME` or the config directory may hold a flag; `ROOT_NOT_ALLOWED` applies only outside git.
15. **Recursive deletes of `/` and pipe-to-shell under yolo (AA19). Closed in revision 8:** the leader chose option 2, so `rm` of `/`, `HOME`, an ancestor of `HOME` or the config directory is in `dangerous` (5.3, row "Recursive removal of a root path"). He did not choose option 3, so a pipe into a shell is not in the list. The text below is the history of the choice. The leader's never list (5.3) names neither `rm -rf /` nor `curl ... | sh`. Today, under an open yolo window, a recursive delete of `/`, of `HOME` or of the config directory is `data-delete`, so the flag grants it unless a deny rule of the permission system or of the auto mode blocks it (5.3, item 1; 5.5, condition 6). A pipe-to-shell such as `curl ... | sh` matches no form, so the flag grants nothing and the permission system alone decides; the leader's settings deny some forms, such as `python3 <(curl ...)`, but not all. The options are:
    - **Keep the list.** Nothing changes, and these two families depend on the permission system's rules, which an allow rule can open.
    - **Add a recursive delete of `/`, `HOME`, an ancestor of `HOME` or the config directory** (`rm -r`, `rm -rf`, `find -delete` on those paths, `/*` included) to `dangerous`. No flag could then grant them, and the guard denies them even when a permission rule allows. A path given through a variable or `~` that the reader cannot expand would count as that path, so some legitimate commands written that way would be refused too. Deleting subfolders is unaffected.
    - **Add pipe-to-shell** (`curl` or `wget` piped into `sh`, `bash`, `python` and the like, and `bash <(curl ...)`) to `dangerous`. The guard then denies it under any flag, even when a permission rule allows, so a session under autopilot can no longer run a remote installer; the leader runs those by hand.
    - The two additions are independent; they can be adopted together or separately. The choice is the leader's.
16. **Pre-release exception to section 12 (revision 8, needs the leader).** Section 12 says that a new key needs a new flag version. Revision 8 adds `git_common_dir` inside version 2, because no version 2 writer or reader has shipped, and the work order for this revision says to bump nothing else. Options: (a) keep version 2 under the pre-release exception of section 12 (recommended, this revision); (b) move to version 3, which changes the `version` value of all 150 cases and the readers' acceptance. The leader confirms (a) or (b).
17. **Fixture changes of revision 8 (list, not open).** Bytes edited to add `git_common_dir`, verdict unchanged (27): v2-on-bare-command, v2-on-decisoes-existing-log, v2-on-expira-null, v2-on-installs-unavailable, v2-on-no-expiry, v2-on-nunca-reordered, v2-on-ok, v2-on-scope-subset, v2-on-worktree-cwd, v2-sleep-ends-now, v2-sleep-in-window, v2-sleep-window-lapsed, v2-slug-accented, v2-yolo-data-delete, v2-yolo-deploy-irreversible, v2-yolo-ends-now, v2-yolo-force-push, v2-yolo-future-60s, v2-yolo-history-rewrite, v2-yolo-install, v2-yolo-merge-main, v2-yolo-window-lapsed, v2-install-mismatch, v2-install-plugin-dir, v2-legivel-free-format, plat-darwin, fs-size-65536 (still 65536 bytes). Bytes and grants changed, the verdict kept (3): v2-yolo-all, v2-yolo-legal, v2-yolo-secret-key (`legal` and `secret-key` not granted). Verdict or grants changed, bytes kept (2): v2-gitlater-same (no `git_common_dir`: `clean` only, no push to the default branch), v2-nogit-yolo (`legal` and `secret-key` not granted). New (5): v2-gitlater-yolo (the revision 7 bytes of `v2-yolo-all`, without the key), v2-git-common-dir-other (BAD_VALUE), v2-git-field-trailing-slash (BAD_VALUE), v2-git-field-number (BAD_TYPE), v2-git-field-null (BAD_TYPE). The controls for "git existed at `--on` (unchanged)" are v2-on-ok and v2-on-worktree-cwd, which carry the key with the same verdict. Totals: 150 cases, 170 grant cases.
18. **`legal` and `secret-key` under yolo (revision 8, needs the leader).** The leader decided that they stay Q under yolo. Revision 8 makes the flag grant neither (5.2, 5.5), so the gates' own prompt keeps working for them. The other option keeps the flag's grant and leaves Q to the gates, which would let the flag through a class the leader kept for himself. The leader confirms this choice, which changes the four grant cases of point 17 and the outside-git yolo row.
19. **A repository recreated at the same path (revision 8, needs the leader, residual).** `git_common_dir` is compared as a string (`project_root` followed by `/.git`). A repository deleted and created again at the same path has the same string, so its git grants come back without `--on`. The file cannot show it. Options: (a) accept it as a residual, as section 3.4 does for a project recreated at the same path (recommended); (b) record an identity of the repository, such as the inode of `.git` or the object id of its first commit, which needs a new key, new fixtures and a new read-time dependency on git. The leader chooses.
20. **Decisions of the coordinator, not of the leader (revision 8, recorded, not open).** These three are not in the leader's eight decisions, and they are not attributed to him. (a) `git push <name>` without `:` is `<name>:<name>` (5.7, rule 2), so ordinary pushes stay free. (b) The hook emits a fixed warning when it writes `--yolo` that the order is highly not recommended; that is the writer's work and it has no fixture. (c) Reading `autopilot_flag.py` with `cat` or `grep` without redirection is an ordinary read, not a flag operation (5.3, listings).

## 16. Platforms

The autopilot runs on Linux, WSL included, and on macOS only. Every other platform is unsupported: Windows first of all, native or through Cygwin or MSYS. In Python the test is `sys.platform` equal to `"linux"` or `"darwin"`.

- **Writer:** on an unsupported platform it refuses every order, `--off` included, with `UNSUPPORTED_PLATFORM` (W17). It checks this before touching the file system, so it creates, writes and deletes nothing: no flag, no lock and no directory.
- **Readers:** on an unsupported platform no flag is valid. Step A0 gives `UNSUPPORTED_PLATFORM` to every candidate, and the selection of 6.4 yields `UNSUPPORTED_PLATFORM` without scanning the directory (R13). The gates behave as if there were no flag. The `plat-*` fixtures pin A0 in pure mode, through `context.platform`.
- **No ACL equivalent.** The rules of 3.1 to 3.3 rely on POSIX owner and mode bits. This contract defines no Windows ACL equivalent and promises none.
- **Conformance** in pure mode (13.3) performs no I/O, so the fixtures and the harness run on any platform, Windows CI included. Materialized mode runs only on supported platforms.
- A flag file copied to an unsupported machine grants nothing there, and the writer does not touch it.
