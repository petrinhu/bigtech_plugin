# Autopilot flag contract, version 2

```text
CONTRACT-ID: bigtech-autopilot-flag
CONTRACT-REVISION: 2
FLAG-VERSION: 2
FIXTURES-DIR: skills/autopilot/tests/fixtures/flags
FIXTURES-COUNT: 81
FIXTURES-SHA256: 423e09c122a6b725ee0888a395941585c2a3966ab6d60f85efa5670054f3b736
```

- **Status:** proposed, revision 2, item AP-3a. Pending the leader's review; AP-2, AP-3b and AP-4 depend on it. The rules carry the leader's decisions of 18/12/2026. Revision 2 settles the points the writer's implementation raised: an invalid file already at the flag path (3.6), the platforms (section 16), the scopes kept by `--sleep` (5.1), control characters in paths (4.1), the decision log (2.4), the machine-wide queue (2.4), the banner (11.1), the proof of origin with its `origem` record after AP-0's measurement (11.2), and the file name that must equal the slug (E22).
- **Keywords:** MUST, MUST NOT, SHOULD, SHOULD NOT and MAY as in RFC 2119.
- **Header:** the conformance test parses the six `KEY: value` lines above (section 13). Each one sits alone on its line.

## 1. Purpose and coupling

The autopilot flag is the leader's authority token for one git repository. While exactly one valid flag covers the session's repository, the gates may let the session act without a prompt. They stay inside the grant the flag records (section 5) and never go beyond it.

The flag file is the only coupling between two codebases that never import each other:
- the **writer**, in the bigtech plugin;
- the **readers**: the leader's gates under `$HOME/.claude/hooks/` and the plugin's own consumers.

Each side implements this document on its own. The fixtures, pinned by hash, prove that both reach the same verdict.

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

The flags live in `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/`. Its rules are in section 3.1.

### 2.2 Repository, main root and slug

A flag belongs to one repository, identified by its **main root**. The writer and the readers compute it with the same procedure:

1. Run `git -C <cwd> rev-parse --path-format=absolute --git-common-dir` (git 2.31 or newer) with three precautions: every environment variable whose name starts with `GIT_` removed, standard input closed, and a 5-second timeout.
2. If git exits non-zero, times out, is missing or prints nothing, the common dir is unknown.
3. Otherwise the common dir `C` is the canonical (realpath) form of the first output line.
4. If the last component of `C` is `.git`, the main root is `C` without that component. Otherwise there is no main root. Bare repositories, submodules and separate git dirs are not supported.
5. If `C` is not a canonical path (4.1), for example because it holds a control character, there is no main root either.

Consequences, all pinned by fixtures:
- The main worktree and every linked worktree share `C`, so one flag covers all of them. A plain subdirectory resolves to the same `C`.
- A repository nested inside the main root, or one that contains it, has its own `C`, so the flag does not pass between them in either direction.
- `project_root` holds the main root, never a linked worktree path.
- A repository whose main root holds a control character cannot hold a flag: the writer refuses it (W3) and readers find no main root (H1).

The flag file is `<slug>.json`, with the slug built from `project_root` like this:

1. Take the last component of `project_root`.
2. Replace every character outside `[A-Za-z0-9_-]` with `-`.
3. Strip leading `-` characters and keep the first 48 characters. If nothing is left, use `proj`.
4. Append `-` and the first 8 lowercase hex digits of the SHA-256 of the UTF-8 bytes of `project_root`.
5. If the result starts with `oneshot-clean-`, prefix it with `p-`.

For example, `/work/proj` gives `proj-277ae841`. Because the slug is deterministic, a repository always maps to the same file.

Readers do not locate a flag by its slug: they find flags by scanning the directory (section 6.4). But every reader that lists or opens a flag MUST require its file name to equal `<slug>.json`, with the slug computed from the file's own `project_root` (step E22, `SLUG_MISMATCH`). So a valid flag copied under another name grants nothing. A plugin-side consumer that needs the current repository's file SHOULD ask the plugin's own helper instead of rebuilding the slug. In particular, the `eficacia` rule that uses the cwd basename as the slug does not hold for version 2 (AP-4).

### 2.3 Reserved names

A directory entry is a flag candidate only when its name ends in `.json` and starts with neither `.` nor `oneshot-clean-`. Readers skip every other entry without logging it as a defect. Those other entries are:
- `oneshot-clean-*.json`: the leader's one-shot cleanup tokens, a separate file family outside this contract;
- dotfiles: the writer's lock (`.lock`) and its temporary files (`.<slug>.json.<random>.tmp`).

### 2.4 Queue (`fila`) and decision log (`decisoes`)

**Queue.** `fila` is `<state>/bigtech-eficacia/fila.md`: the eficacia skill's queue, one file for the whole machine (leader decision of 18/12/2026). `<state>` is `$XDG_STATE_HOME` when that variable is set and non-empty, and `$HOME/.local/state` otherwise, which is the rule of the eficacia hooks. When the result is not a canonical path (4.1), for example with a relative `XDG_STATE_HOME`, the writer refuses the order.
- The queue holds what the sessions of every repository would have asked the leader while he sleeps. The eficacia hooks write it. Delivery for one repository is `vigia.sh entregar --projeto <main root>`, which filters it by project (AP-4b).
- The writer only records the path. It never creates, reads, empties, moves or archives the queue.
- At `--wake`, and at `--on` from `SLEEP`, the writer only reports that the queue is due for delivery. The autopilot skill then runs `entregar` (AP-5).
- A lapsed sleep window leaves the queue untouched.

**Decision log.** `decisoes` is the project's single decision log (leader decision of 18/12/2026): the project's existing decision log when it has one, and otherwise `<project_root>/docs/decisoes_autopilot.md`, created only when missing. The writer resolves it under the lock, taking the first rule that applies:
1. When it rewrites a valid flag, it keeps that flag's `decisoes`, so the log does not move while the flag lives.
2. The existing log is the first of these paths that `lstat` shows as a regular file, not a symbolic link: `<project_root>/docs/decisoes.md`, then `<project_root>/decisoes.md`. This list is provisional (section 15, point 5).
3. Otherwise the log is `<project_root>/docs/decisoes_autopilot.md`.

The writer neither creates nor opens the log. The session's first appended entry creates it (protocol, section 6). Whoever appends SHOULD open it with `O_WRONLY | O_APPEND | O_CREAT | O_NOFOLLOW`, so that a missing file is created, an existing one is never truncated and a symbolic link is not followed. Because `project_root` is the main root, a session in a linked worktree records in the main worktree's log.

Readers check the shape of both paths (steps E20 and E21) and never open the files.

## 3. File-system rules

### 3.1 Directory

The flag directory MUST be a real directory, not a symbolic link, owned by the user the reader runs as, with permission bits exactly `0700`. Otherwise every candidate in it is `DIR_UNSAFE`.

- **Missing directory:** the writer creates it with mode `0700`.
- **Other mode:** the writer resets it to `0700`.
- **Symbolic link or another owner:** the writer refuses to write.

### 3.2 Flag file

A flag file MUST meet all of these:
- a regular file, not a symbolic link;
- owned by the reader's effective uid;
- permission bits (`st_mode & 07777`) exactly `0600`;
- at most 65536 bytes;
- UTF-8 JSON with no byte order mark.

### 3.3 How a reader opens a flag

1. `lstat` the path. A symbolic link is `SYMLINK` and is not opened.
2. `open` it with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC`. `ELOOP` means `SYMLINK`. On any other failure, judge steps A3 to A6 on the `lstat` facts; the reason is `UNREADABLE` only if they all pass, so an unopenable mode `0000` file is still `WRONG_MODE`.
3. `fstat` the descriptor and take type, owner, mode and size from it. If `(st_dev, st_ino)` differs from the `lstat`, the file was swapped: `UNREADABLE`.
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

`--off` unlinks `<dir>/<slug>.json` under the same lock, whatever it holds (3.6). Like every other order, it needs the human-origin proof (W2).

**Terminal fallback.** The leader can always turn flags off from a terminal, and this is the only path when the proof is unavailable:
- `python3 $HOME/.claude/hooks/autonomo_mode.py off --tudo` deletes every flag and every one-shot cleanup token in the directory, of any version.
- `off --projeto <main root>` deletes only that repository's flags. Plain `off` compares the cwd literally, so from a subdirectory or a linked worktree it finds nothing.
- The tool looks only in `$HOME/.claude/autonomo/`, so it misses flags kept elsewhere through `CLAUDE_CONFIG_DIR`.

Deleting a flag only removes authority, so any of the leader's own tools MAY delete one at any time. Readers never delete.

### 3.6 An invalid file already at the flag path

Under the lock, before it applies any order, the writer judges the entry already at `<dir>/<slug>.json`, if there is one. It runs its own implementation of section 6 with its own uid, the order's clock reading and the session's git common dir: stages A2 to F and H, with stage G skipped (W12). Stage A1 is the directory rule of 3.1.

- **Valid entry:** section 8 decides from its stored state.
- **Invalid entry, any reason:** a version 1 flag, a symbolic link, a directory, a wrong mode or a flag of another repository at that path all count. Every order except `--off` is refused with `EXISTENTE_INVALIDO`. The writer writes nothing and tells the leader the reason code and that `--off` removes the entry.
- **`--off`** unlinks the entry whatever it holds. For a symbolic link it removes the link itself, never its target. A directory cannot be unlinked: `--off` reports the failure and removes nothing.

The rationale: a file the writer cannot read as a valid flag may be a hand edit, a copy or tampering. Overwriting it would hide it, and only an order typed by the leader may remove it.

## 4. Fields

The schema is closed. A key outside this table is `UNKNOWN_FIELD`, and the nested objects have exact key sets as well.

| Key | JSON type | Presence | Rule | Meaning |
|---|---|---|---|---|
| `version` | integer | always | exactly `2` | Format version. |
| `project_root` | string | always | canonical path | Main root of the repository (2.2). |
| `ligado_em_epoch` | integer | always | `0 < v < 2^53` | When the current activation began, in Unix seconds. **Informational:** age never expires or degrades a flag. |
| `ligado_em_legivel` | string | always | 1 to 64 characters | The same instant in local time, `%Y-%m-%dT%H:%M:%S%z`. Informational. |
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
| `ordem_verbatim` | string | always | at least one non-whitespace character | The leader's order that produced this content, verbatim. |
| `origem` | object | always | exactly the four members below | Audit record of the prompt that carried the order (11.2). It proves nothing by itself. |
| `origem.comando` | string | always | `"/autopilot"` or `"/bigtech:autopilot"` | The command form the raw prompt started with (11.2). |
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
  - It holds no control character: U+0000 to U+001F and U+007F are invalid anywhere in it. JSON must escape the first range (`\n`, `\u001b`), while U+007F may appear raw; both are invalid here. The rule covers `project_root`, `fila`, `decisoes` and the main root of 2.2.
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
| `push` | Publishing commits to a remote branch, the default branch included, without discarding remote history: no forced update, no ref deletion, no mirror or prune. A push whose destination is the default branch counts as a push, whatever its source branch. |
| `merge` | Merging into a branch that is **not** the default branch, locally or through the forge (for example a pull request whose base is not the default branch). Merging into the default branch also needs `merge-main` (5.2). |
| `tag` | Creating a tag, publishing it and creating a release from it. Never moving, replacing or deleting an existing tag. |
| `clean` | Deleting regenerable build or temporary directories through the leader's cleanup utility, under that utility's own allowlist and gate. |

The default scopes are all four: `push`, `merge`, `tag` and `clean` (leader decision of 18/12/2026). The writer writes them when an order creates the file and when `--on` rewrites the scopes. `--sleep`, `--wake` and `--yolo` applied to an existing file keep its current `escopos`, as the tables of section 8 say. A flag MAY carry any non-empty subset.

Pushing to the default branch is part of `push` (leader decision of 18/12/2026). A repository that publishes only on its default branch therefore stays publishable under nivel on and while the leader sleeps. Merging into the default branch is not part of `merge`: it needs nivel yolo with `merge-main`.

### 5.2 Irreversible classes (`irreversivel`, yolo only, only while its window is open)

`--yolo` grants all eight classes below, and the order has no syntax to choose among them (leader decision of 18/12/2026). The writer therefore always records the whole set. Readers still accept any non-empty subset as data and grant only what the file names (fixtures `v2-yolo-<class>`), because a narrower grant is never wider than the leader's.

| Class | Covers |
|---|---|
| `force-push` | Any publication that can discard or replace remote history or refs: forced push, ref deletion, mirror, prune. |
| `history-rewrite` | Rewriting commits or tags that are already published: rebase, amend, filter, re-pointing a tag. |
| `data-delete` | Deleting data that the repository or the build cannot regenerate: files outside the cleanup allowlist, database rows or tables, remote artifacts such as releases or packages. |
| `deploy-irreversible` | A production change without rollback, such as a database schema change, a key rotation, or a permission or login change in production. |
| `legal` | An act with legal effect in the leader's name: filing, signing or sending a formal document, accepting terms. |
| `secret-key` | Creating, rotating, revoking, uploading or exporting a credential: tokens, keys, repository or CI secrets. |
| `merge-main` | Merging into the default branch, locally (a merge while the default branch is checked out) or through the forge (merging a pull request whose base is the default branch). Pushing to the default branch is `push`, not this class. |
| `install` | Downloading, installing, removing or updating a system package, library, tool, extension or model. |

### 5.3 Never classes (`nunca`)

| Class | Covers |
|---|---|
| `spend` | Spending money or paid credit. |
| `dangerous` | Whatever the permission system treats as dangerous, that is, deny rules and the auto-mode soft-deny defaults (AP-0 measures them), plus actions that endanger the machine, its data or third parties. |

No flag can grant a never class, so these are not valid members of `irreversivel` either. Membership of `dangerous` is reader policy (AP-2). A flag never turns a block into an allow.

### 5.4 Default branch

The default branch is the branch the remote's `HEAD` points to. A reader that cannot determine it MUST treat `main` and `master` as default branches. It SHOULD treat a target it cannot classify as the default branch (fail-closed). Since a push to the default branch is a plain `push`, the distinction matters only for merges.

### 5.5 Combination rule

A reader authorizes an operation through the flag only when all of these hold:
1. the flag is the single valid flag for the session (6.4);
2. every scope the operation needs is in the effective `escopos`;
3. every irreversible class the operation falls in is in the effective `irreversivel`;
4. the operation falls in no never class;
5. the reader's own extra conditions hold, for example a literal valve or a green-wave gate.

This table fixes what each operation needs. The conformance form encodes the operation in the `grants` cases (13.2); the last two rows have none.

| Operation | Conformance form | Needs |
|---|---|---|
| Pushing a non-default branch | `{"op": "push", "target": "other"}` | `push` |
| Pushing the default branch | `{"op": "push", "target": "default"}` | `push` |
| Merging into a non-default branch | `{"op": "merge", "target": "other"}` | `merge` |
| Merging into the default branch, locally or by pull request | `{"op": "merge", "target": "default"}` | `merge` and `merge-main` |
| Creating or publishing a tag or a release | `{"op": "tag"}` | `tag` |
| Deleting a regenerable build directory | `{"op": "clean"}` | `clean` |
| Forced push of any branch | none | `push` and `force-push` |
| Deleting a source file | none | `data-delete` |

`authorize(verdict, operation)` is the pure form of conditions 1 to 3 for the six encoded operations. It is true only when `valid` is true and every need is in the effective `escopos` or the effective `irreversivel`. Conditions 4 and 5 depend on the reader and stay outside it.

### 5.6 Effective grant

The last stage of the algorithm (stage I) yields `effective = {nivel, dormindo, escopos, irreversivel}`. A lapsed window makes it differ from the stored values:
- after a lapsed yolo, the flag reads as `nivel` `on` with `irreversivel` `[]`;
- after a lapsed sleep, it reads as `dormindo` `false`.

Readers decide with `effective` only. `dormindo` never widens a grant. A reader MAY use it to turn a would-be prompt into a refusal, since nobody is there to answer.

## 6. Validation algorithm

### 6.1 Inputs

The algorithm is the function `validate(bytes, context) -> (valid, reason, effective)`. It takes:
- `bytes`: the content of the flag file;
- `context.now`: the clock, read once per evaluation;
- `context.reader_uid`;
- the directory and file facts (3.1 to 3.3);
- the session's git common dir (2.2, step 3);
- `context.settings`: the parsed `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json`, or null when that file is missing, unreadable or not JSON;
- the list of current installs, which is informational and never changes the verdict (4.2).

In live mode an I/O layer gathers the context. In pure mode (section 13) the context comes from the verdict file, and the function performs no I/O: no `stat`, no `realpath`, no `git`, no clock.

### 6.2 Steps

The steps run in this order, and the first one that fails decides the reason. An exception, or a value that no step anticipates, makes the flag inactive: the reason is `INTERNAL_ERROR` when no step code applies. A failure never becomes a grant.

**Stage A: container**

| Step | Fails when | Code |
|---|---|---|
| A1 | The directory is not a directory, is a symbolic link, is not owned by `reader_uid`, or its mode is not exactly `0700`. | `DIR_UNSAFE` |
| A2 | The flag path is a symbolic link. | `SYMLINK` |
| A3 | It is not a regular file. | `NOT_REGULAR_FILE` |
| A4 | Its owner is not `reader_uid`. | `WRONG_OWNER` |
| A5 | Its permission bits are not exactly `0600`. | `WRONG_MODE` |
| A6 | It holds more than 65536 bytes. | `TOO_LARGE` |
| A7 | Opening or reading it fails. | `UNREADABLE` |

**Stage B: decoding.** Every failure here is `MALFORMED`.
- B1. The bytes start with `EF BB BF` or are not valid UTF-8.
- B2. The text is not exactly one RFC 8259 JSON value, contains `NaN`, `Infinity` or `-Infinity`, or holds an object (at any depth) with a repeated member name.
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
- E17. `ordem_verbatim`: a string with at least one character other than U+0009, U+000A, U+000D and U+0020.
- E18. `origem`, checked in this order:
  - not an object: `BAD_TYPE`;
  - a member missing: `MISSING_FIELD`;
  - an extra member: `UNKNOWN_FIELD`;
  - then `comando` (a string, then one of the two forms), `prompt_id`, `session_id` and `prompt_sha256`, in that order, each with its type and pattern.
- E19. `escritor`: an object with an exact member set, checked in the same order and with the same codes as E18.
  - Then `plugin`, a string equal to `"bigtech"`.
  - Then `versao`, matching its pattern.
  - Then `install_id`, 64 lowercase hex digits.
- E20. `fila`: a string that is a canonical path ending in `/bigtech-eficacia/fila.md`.
- E21. `decisoes`: a string that is a canonical path, starts with `project_root` followed by `/`, and ends in `.md`. So `/work/proj-evil/docs/decisoes.md` is outside `/work/proj`, and `/work/proj/.envrc` is not a log.
- E22. The flag's file name is not exactly the slug of `project_root` (2.2) followed by `.json`: `SLUG_MISMATCH`. In pure mode the name is `context.file.name`.

**Stage F: windows.** Only the windows the flag has are checked.

| Step | Window | Fails when | Code |
|---|---|---|---|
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
- H1. The git common dir is unknown, is not a canonical path, or its last component is not `.git`: `PROJECT_UNRESOLVED`.
- H2. The common dir without its last component is not exactly `project_root`: `PROJECT_MISMATCH`.

**Stage I: result (the flag is valid)**
- I1. `nivel` is `"yolo"` and `now >= yolo_expira_epoch`: `OK_YOLO_DEGRADED`. Effective `nivel` is `on` and `irreversivel` is `[]`.
- I2. `dormindo` is `true` and `now >= sleep_expira_epoch`: `OK_SLEEP_DEGRADED`. Effective `dormindo` is `false`.
- I3. Otherwise `OK`, with effective values equal to the stored ones (`irreversivel` is `[]` outside yolo).

### 6.3 Reason codes (closed list)

| Code | Valid | Stage | Meaning |
|---|---|---|---|
| `OK` | yes | I | Active as stored. |
| `OK_YOLO_DEGRADED` | yes | I | Yolo window lapsed: active as nivel on. |
| `OK_SLEEP_DEGRADED` | yes | I | Sleep window lapsed: active as awake nivel on; the queue still waits for delivery (2.4). |
| `DIR_UNSAFE` | no | A | The flag directory is not a real `0700` directory of the reader's user. |
| `SYMLINK` | no | A | The flag path is a symbolic link. |
| `NOT_REGULAR_FILE` | no | A | The flag path is not a regular file. |
| `WRONG_OWNER` | no | A | The file owner is not the reader's uid. |
| `WRONG_MODE` | no | A | Permission bits not exactly `0600`. |
| `TOO_LARGE` | no | A | More than 65536 bytes. |
| `UNREADABLE` | no | A | Open or read failed, or the file was swapped while being opened. |
| `MALFORMED` | no | B | Not a strict UTF-8 JSON object: BOM, syntax error, repeated member or `NaN`. |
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
| `FUTURE_DATED` | no | F | A window starts more than 60 s after now. |
| `PLUGIN_DISABLED` | no | G | `bigtech@petrinhu` is not enabled in the user settings. |
| `PROJECT_UNRESOLVED` | no | H | The session has no main root: no repository, a submodule or a bare repository. |
| `SLUG_MISMATCH` | no | E | The file name is not the slug of the flag's own `project_root`: a copied or renamed flag. |
| `PROJECT_MISMATCH` | no | H | The flag belongs to another repository. |
| `INTERNAL_ERROR` | no | any | Unexpected failure in the reader itself. There is no fixture for it. |

### 6.4 Selecting the active flag

0. On an unsupported platform (section 16), the outcome is `UNSUPPORTED_PLATFORM`, which is inactive, and nothing is scanned.
1. If the flag directory does not exist, the outcome is `NO_FLAG`.
2. Collect the candidates (2.3) and evaluate each one with the same `now` and `settings`. Log one line per candidate with its file name and reason code.
3. Exactly one valid candidate gives `ACTIVE`, with that candidate's effective grant.
4. No valid candidate gives `NONE_VALID`, or `NO_FLAG` when there was no candidate at all.
5. Two or more valid candidates give `AMBIGUOUS`, which is **inactive**. Step E22 rules this out within one directory, since one `project_root` has one name; the outcome stays defined as a fail-closed safety net.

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
- **Clock:**
  - A window may not start more than 60 s after `now` (`FUTURE_DATED`).
  - A clock that jumps backwards can lengthen an open window by the size of the jump. That cost is accepted.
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

**`--yolo`** (no argument: it grants all eight classes of 5.2)

| From | Result |
|---|---|
| `OFF` | `YOLO`: the file is created with the default scopes and all eight classes, and the yolo window starts now. |
| `ON` | `YOLO`: all eight classes, the window starts now and `escopos` is kept. |
| `SLEEP` | **Refused**: sleep and yolo never coexist, so wake first. |
| `YOLO` (open) | `YOLO`: the window restarts now; the classes stay all eight and `escopos` is kept. |

**`--off`**

| From | Result |
|---|---|
| `OFF` | No write. |
| `ON`, `SLEEP` or `YOLO` | The file is deleted. |

Rules:
- Every order, `--off` included, needs the human-origin proof (W2). Without it the writer writes and deletes nothing, and the leader turns flags off through the terminal fallback (3.5).
- `--status` never writes, so a guard MAY leave it free to the agent; whether P12b does is AP-2's decision.
- `ligado_em_*` is set when the file is created and kept on every later write, until `--off`.
- `escopos` is written only when the file is created and by `--on`, both times with the default scopes (5.1); every other transition keeps it.
- Before any transition, the writer judges the entry already at the flag path (3.6). An invalid one refuses every order except `--off`.
- Combined orders:
  - `--off` with anything is `--off`.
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
- The writer MAY delete version 1 files of the same repository under other names when it writes, since they are inert anyway. A version 1 file at the writer's own flag path is an invalid entry (3.6): only `--off` removes it.

Implementers porting the old reader MUST NOT carry over its habits:

| Old reader habit | Caught by |
|---|---|
| Mode checked with the mask `mode & 0o022` | `fs-mode-0644`, `fs-mode-0400` |
| `isfile` plus `stat`, which follow symbolic links | `fs-symlink` |
| Repository matched by cwd prefix | `v2-nested-repo-cwd`, `v2-on-worktree-cwd`, `v2-submodule-cwd` |
| `version` compared with `==` | `version-float` |
| A JSON parser that keeps duplicate members | `json-duplicate-key` |
| The first valid file wins | section 6.4 |
| The file name is never checked | `v2-slug-mismatch` |
| The 24 h flag expiry | gone: no age limit (section 7), `v2-on-no-expiry` |

## 10. Reader obligations

- **R1.** Run section 6 exactly and in order, fail-closed.
- **R2.** Accept version 2 only.
- **R3.** Open flags as in 3.3: `lstat`, `O_NOFOLLOW`, `fstat` on the descriptor, the inode match and the size cap.
- **R4.** Never create, modify, rename, `chmod` or delete a flag, the queue or the decision log. Degradation is computed, not written.
- **R5.** Read the clock and the settings once per evaluation, and evaluate again for every decision. Never cache across decisions: the leader can turn the flag off at any moment.
- **R6.** Check the plugin-enabled rule (G1) on every evaluation. **Only readers check it:** the writer cannot run while the plugin is disabled, so the rule can only live in the readers.
- **R7.** Never let `install_id` or the current installs change a verdict (4.2). A reader MAY display them.
- **R8.** Resolve the project with 2.2, by exact main-root equality, never by cwd prefix.
- **R9.** Select as in 6.4. `AMBIGUOUS` is inactive.
- **R10.** Grant only within the effective grant and the combination rule (5.5).
  - Never grant a never class.
  - `dormindo` never widens a grant.
  - A reader MAY add its own conditions and MUST NOT grant beyond the flag.
- **R11.** Log the file name and reason code of every candidate, and the selection outcome. Logging `ordem_verbatim` is not required.
- **R12.** Expose the pure functions `validate` (6.1) and `authorize` (5.5) to the conformance test (section 13).
- **R13.** On an unsupported platform, grant nothing through any flag (section 16).

## 11. Writer obligations

- **W1.** Be the only writer of version 2 (AP-3b).
- **W2.** Act only on an order proven to come from the leader's typed prompt, by the proof of 11.2.
  - This holds for every subcommand, `--off` included (leader decision of 18/12/2026).
  - Never act on a model tool call, a scheduled or looped prompt, a channel event, a task notification or another session's message.
  - Without the proof, write and delete nothing, and point the leader to the terminal fallback (3.5).
- **W3.** Compute `project_root` with 2.2 from the session cwd. Refuse to write outside a supported repository, which includes a main root that holds a control character (`PROJECT_UNRESOLVED`).
- **W4.** Name the file with the slug of 2.2, keeping one flag per repository.
- **W5.** Fill every field as in section 4, from a single clock reading.
  - Windows are exact: `+28800` for yolo and `+36000` for sleep.
  - The `*_legivel` strings are in local time, `%Y-%m-%dT%H:%M:%S%z`.
  - Omit `expira_*`, the yolo-only keys outside yolo and the sleep-only keys outside sleep.
  - In yolo, record all eight classes of 5.2.
  - Resolve `fila` and `decisoes` with the rules of 2.4. Neither is an input of the order.
- **W6.** Record:
  - the order verbatim in `ordem_verbatim`;
  - the command form in `origem.comando`, the payload's `prompt_id` and `session_id`, and the hash of the full prompt in `origem.prompt_sha256`;
  - `escritor`, with the writer's own `install_id` (4.2).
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
- **W16.** Judge the entry already at the flag path before any transition (3.6). Refuse every order except `--off` with `EXISTENTE_INVALIDO` when it is invalid.
- **W17.** On an unsupported platform, refuse every order, `--off` included, with `UNSUPPORTED_PLATFORM`, before touching the file system (section 16).

### 11.1 Banner (plugin hook and skill, not the writer)

The banner is an obligation of the plugin's `UserPromptSubmit` hook and of the autopilot skill (leader decision of 18/12/2026). AP-5 and AP-6 decide its text, for example "autopilot ligado há 3h". The writer neither formats nor emits it.

**When.** In a repository covered by a valid flag, the banner is shown at **every** leader prompt the hook handles, for as long as the flag is active (leader decision of 18/12/2026). There is no first-prompt-only mode.

**What.** The banner gives:
- the effective state: nivel, `dormindo`, and the end of each open window;
- the flag's age, computed from `ligado_em_epoch`.

**Revived flag.** Because the banner appears at every prompt, a flag revived by re-enabling the plugin (section 7) shows up at the next prompt anyway. The hook MAY also detect the re-enable and say in the banner that the flag was revived; how it detects it is AP-6's choice. That detection only adds wording and never decides whether the banner is shown.

### 11.2 Proof of origin

AP-0 measured the `UserPromptSubmit` payload on 18/12/2026:
- its keys are only `cwd`, `hook_event_name`, `permission_mode`, `prompt`, `prompt_id`, `scratchpad_dir`, `session_id` and `transcript_path`, so it has no origin field;
- a scheduled wake-up prompt arrives identical to a typed one;
- at hook time the transcript usually does not hold the current prompt yet (7 of 9 cases).

So neither the payload nor the transcript can prove origin. The proof is the following, and nothing else (leader decision of 18/12/2026). There is no transcript-based proof.
1. **Anchored text.** The raw `prompt` starts, at its first character, with `/autopilot` or `/bigtech:autopilot`, followed by the end of the prompt or by whitespace. Both forms are accepted, because the interface may autocomplete the bare name to the namespaced one. Any other prefix, leading whitespace or another plugin's namespace is not the command.
2. **No envelope.** The writer refuses a prompt that carries any envelope: a task notification, a message from another session or a channel event. AP-6 lists the markers.
3. **No scheduling.** The leader-side guard P12c (AP-2) denies the scheduling tools, such as a wake-up, a cron job or a message to a session, whenever their input contains either command form. No agent can therefore schedule the order for later.

The writer records the form it matched in `origem.comando`, with the payload's `prompt_id` and `session_id`. Readers check only the shape of `origem` (E18), because a file cannot carry the proof.

## 12. Evolution

**A new flag version** is needed when a key is added, removed or renamed, or a meaning changes. It ships in this order:
1. the new contract and its fixtures;
2. every reader accepts the new version and passes conformance;
3. only then does the writer write it.

A writer that runs ahead produces inert flags (`UNSUPPORTED_VERSION`): the failure is fail-closed and visible.

**A revision within version 2** ships in a fixed order:
- a change that makes readers accept more goes to the readers first;
- a change that makes them accept less goes to the writer first.

Every revision updates the fixtures, `FIXTURES-COUNT`, `FIXTURES-SHA256` and `CONTRACT-REVISION` together.

Revision 2 changes what readers accept (4.1, E20, E21) before any version 2 writer or reader has shipped, so both adopt it together, ahead of the first release.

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

### 13.2 Verdict file

The verdict file is strict JSON (stage B rules) with exactly these members:

```json
{
  "case": "<case, equal to the file stem>",
  "note": "<one sentence: what the case exercises>",
  "context": {
    "now": 1797000000,
    "reader_uid": 1000,
    "dir": {"is_dir": true, "is_symlink": false, "uid": 1000, "mode": "0700"},
    "file": {"name": "<on-disk flag file name>", "is_regular": true, "is_symlink": false,
             "uid": 1000, "mode": "0600", "readable": true},
    "session": {"cwd": "<informational>", "git_common_dir": "<absolute path as git printed it, or null>"},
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
- `grants` holds the grant cases: each one pairs an `operation`, in the conformance form of 5.5, with the decision `allowed` that `authorize` must return for the verdict this case computes. In pure mode the case's own verdict stands in for the selection of 6.4. Most cases carry `[]`.
- `installs` lists the current installs (4.2) and is informational: validators MUST NOT let it change the verdict, and `v2-install-mismatch` and `v2-install-plugin-dir` check exactly that. It is `null` when no install record could be read.
- `effective` is `null` when `valid` is false.
- The size checked by A6 is the byte length of `<case>.json`.
- The name checked by E22 comes from `context.file.name`, not from the fixture's own name.

### 13.3 Modes

- **Pure mode** is mandatory. The validator reads `context` instead of the file system, git, the clock, the settings and the install records. Paths are compared exactly as given.
- **Materialized mode** is optional and suits stage A and the file name.
  - Build a temporary config directory and write the bytes with the given mode.
  - For `fs-symlink`, create the symbolic link pointing at a valid `0600` file.
  - Write `settings.json`, and inject `now` and the git common dir.
  - Cases that need another uid stay in pure mode only.

### 13.4 Verdict equality

Two verdicts are equal when `valid` and `reason` are equal and `effective` matches. `effective` matches when both are null, or when both have equal `nivel`, equal `dormindo`, and equal `escopos` and `irreversivel` compared as sets. A case passes when its verdict is equal to the expected one and every one of its grant cases returns the expected `allowed`.

### 13.5 Harness

- Evaluate every `*.verdict.json` in bytewise name order.
  - Every verdict must have its flag file, and every flag file must have a verdict.
  - Print one line per failing case, with the expected and the actual verdict or the failing grant case.
  - End with `found N / analyzed M / failed K` and the number of grant cases checked.
  - A grant case whose `operation` is not one of the six conformance forms is a fixture error and fails the run.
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
2. It reads the header lines of `<installPath>/skills/autopilot/references/flag-v2.md` for every installed `bigtech@petrinhu` (4.2) and requires the same three values. A missing or unreadable document fails the test.
3. It runs the harness of 13.5 on the pinned copy with the leader's validator.

Re-pinning is a deliberate act:
1. Review the diff of the fixtures and of this document.
2. Copy the fixtures.
3. Update the pin record.
4. Run the test.

**Plugin side.** The plugin's own test (AP-6) runs the plugin's validator over the same directory, under the same harness rules.

## 14. Fixture index

Unless the note says otherwise, every case shares one context:
- `now` is 1797000000 and `reader_uid` is 1000;
- the session is in `/work/proj/src`, with git common dir `/work/proj/.git`;
- the plugin is enabled and installed at the version that wrote the flag.

All paths are fictional. The eight `v2-yolo-<class>` cases hold a single class each: valid as data, although the writer always records all eight (5.2).

Eleven cases also carry grant cases (13.2), 25 in all:
- `v2-on-ok`, `v2-on-scope-subset`, `v2-sleep-in-window` and `v2-sleep-window-lapsed`: a push to the default branch is allowed under nivel on and while sleeping, and a merge into it is not;
- `v2-yolo-all`, `v2-yolo-merge-main`, `v2-yolo-force-push`, `v2-yolo-window-lapsed` and `v2-yolo-ends-now`: only an open yolo window with `merge-main` allows a merge into the default branch;
- `v1-flag` and `v2-plugin-disabled`: an invalid flag allows nothing.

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
| `v2-yolo-all` | yes | `OK` | What the writer writes for `--yolo`: all eight irreversible classes, 30 min into the 8 h window. Grants: a merge into the default branch is allowed. |
| `v2-yolo-force-push` | yes | `OK` | Yolo with the single irreversible class `force-push`, 30 min into the 8 h window. |
| `v2-yolo-history-rewrite` | yes | `OK` | Yolo with the single irreversible class `history-rewrite`, 30 min into the 8 h window. |
| `v2-yolo-data-delete` | yes | `OK` | Yolo with the single irreversible class `data-delete`, 30 min into the 8 h window. |
| `v2-yolo-deploy-irreversible` | yes | `OK` | Yolo with the single irreversible class `deploy-irreversible`, 30 min into the 8 h window. |
| `v2-yolo-legal` | yes | `OK` | Yolo with the single irreversible class `legal`, 30 min into the 8 h window. |
| `v2-yolo-secret-key` | yes | `OK` | Yolo with the single irreversible class `secret-key`, 30 min into the 8 h window. |
| `v2-yolo-merge-main` | yes | `OK` | Yolo with the single irreversible class `merge-main`, 30 min into the 8 h window. |
| `v2-yolo-install` | yes | `OK` | Yolo with the single irreversible class `install`, 30 min into the 8 h window. |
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
| `v2-no-repo-cwd` | no | `PROJECT_UNRESOLVED` | Session outside any repository (git failed or timed out): `git_common_dir` is null. |
| `json-truncated` | no | `MALFORMED` | JSON truncated in the middle of the object. |
| `json-duplicate-key` | no | `MALFORMED` | `nivel` appears twice. A lenient parser keeps the last value (yolo) and reports another reason. |
| `json-bom` | no | `MALFORMED` | A valid flag preceded by a UTF-8 byte order mark. |
| `fs-dir-0755` | no | `DIR_UNSAFE` | The flag directory has mode 0755 instead of 0700. |
| `fs-symlink` | no | `SYMLINK` | The flag path is a symbolic link to a regular 0600 file that holds these valid bytes. |
| `fs-not-regular` | no | `NOT_REGULAR_FILE` | The flag path is a directory (or a FIFO) named like a flag. |
| `fs-wrong-owner` | no | `WRONG_OWNER` | The file belongs to uid 1001, while the reader runs as uid 1000. |
| `fs-mode-0644` | no | `WRONG_MODE` | Mode 0644, readable by group and others; the old mask check accepted it. |
| `fs-mode-0400` | no | `WRONG_MODE` | Mode 0400: the mode must be exactly 0600, so read-only is not accepted either. |
| `fs-too-large` | no | `TOO_LARGE` | A valid flag of more than 65536 bytes, padded through `ordem_verbatim`. |
| `fs-unreadable` | no | `UNREADABLE` | Open or read fails, for example with `EACCES` or `EIO`. |

## 15. Provisional points

These points stay provisional until AP-0 or AP-1 reports, or the leader rules on them. The points the leader settled on 18/12/2026 now live in the body:
- `install_id` is informational (4.2);
- `clean` is among the default scopes, and a push to the default branch is part of `push` (5.1);
- the transitions and the `--awake` alias (section 8);
- `--off` needs the proof, and the terminal fallback covers its absence (3.5, W2);
- disabling the plugin suspends a flag, and the banner, shown at every prompt while a flag is active, shows a revived one (section 7, 11.1);
- the rollout order (section 12);
- `--yolo` grants all eight classes (5.2), the machine-wide queue and the decision log (2.4);
- the proof of origin and the `origem` record (11.2), after AP-0's measurement.

1. **`origem` values.** Resolved in revision 2: AP-0 found no origin field in the payload, so `turnOrigin` and `promptSource` are gone, and `origem` records `comando`, `prompt_id`, `session_id` and `prompt_sha256` (11.2).
2. **Membership of `dangerous`.** It is reader policy (AP-2), taken from AP-0's measurement of the auto-mode soft-deny defaults.
3. **Unsupported layouts.** Submodules, bare repositories and separate git dirs cannot hold a flag (`PROJECT_UNRESOLVED`).
4. **Settings scope.** Readers consult only `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json` for enablement; a project-level `enabledPlugins` is ignored.
5. **Names of an existing decision log.** The writer looks for `docs/decisoes.md`, then `decisoes.md` (2.4). Another name needs a contract revision. Readers accept any `.md` path inside `project_root`, so extending the list changes no reader.

## 16. Platforms

The autopilot runs on Linux, WSL included, and on macOS only. Every other platform is unsupported: Windows first of all, native or through Cygwin or MSYS. In Python the test is `sys.platform` equal to `"linux"` or `"darwin"`.

- **Writer:** on an unsupported platform it refuses every order, `--off` included, with `UNSUPPORTED_PLATFORM` (W17). It checks this before touching the file system, so it creates, writes and deletes nothing: no flag, no lock and no directory.
- **Readers:** on an unsupported platform no flag is valid. The selection of 6.4 yields `UNSUPPORTED_PLATFORM`, which is inactive, without scanning the directory (R13). The gates behave as if there were no flag.
- **No ACL equivalent.** The rules of 3.1 to 3.3 rely on POSIX owner and mode bits. This contract defines no Windows ACL equivalent and promises none.
- **Conformance** in pure mode (13.3) performs no I/O, so the fixtures and the harness run on any platform, Windows CI included. Materialized mode runs only on supported platforms.
- A flag file copied to an unsupported machine grants nothing there, and the writer does not touch it.
