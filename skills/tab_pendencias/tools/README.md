# tools/ -- generic core (freshness, intake, audit, fix)

Local, deterministic and **stdlib-only** scripts of the `tab_pendencias` product.
They cover table freshness during the sprint (local Layer 2), the intake pipeline
(ADR-0002), audit/auto-fix, and helpers (lock, WSJF, bus, signals).

Normative detail in [`../references/`](../references/). Skill contract in
[`../SKILL.md`](../SKILL.md).

Monorepo layout (D-4): Python scripts here; POSIX shims + `_chain.sh` in
[`hooks/`](hooks/); pytest suite in [`../tests/`](../tests/).

## Inventory (v1.2)

| Module | Function |
|---|---|
| `todo_lib.py` | Table parser, predicates, INI config, residual INBOX |
| `todo_intake.py` | `--add` / `--drain` engine (cascade L0/SCOPED/FULL/residual) |
| `intake_agent_bridge.py` | `DISCOVERED_WORK` -> judgment flags (no LLM) |
| `intake_journal.py` | Write-ahead intake journal + orphans |
| `todo_lock.py` | `TodoWriteLock` on the apply of intake/drain/fix |
| `todo_audit.py` | Structural audit (CHK-01..14, core/casa profiles) |
| `todo_fix.py` | Auto-fix: 2 classes (`escapar_pipe_cru`, `remover_fragmento_duplicado`) |
| `todo_migrate_inbox.py` | Migrates legacy layout (INBOX after the table) to the canonical order (`--check`/dry-run/`--apply`) |
| `todo_sync.py` | Advances `⏳`/`🔄` → `🔍` from IDs in commits |
| `todo_health.py` | Health report + `TAB_*` lines |
| `todo_freshness.py` | Logic of the post-commit warning (warn-only) |
| `session_signals.py` | Freshness predicates (`TAB_*`); read-only |
| `wsjf.py` | WSJF Fibonacci `(1,2,3,5,8,13,20)`; topology **before** score |
| `bus_contract.py` | Bus message contract (the sender does not score) |
| `concurrent_inbox.py` | Fallback `inbox/*.md` between sessions with no orchestrator |
| `es_confinada.py` + `es_confinada_win.py` | Single I/O module (POSIX + Windows backend): every read and write of the tools goes through it; never follows a link; refuses FIFO, hard link, foreign owner, oversized file and too many entries |
| `git_cru.py` | Read-only git gate: plumbing only, run in a private shadow folder without the repository's config and hooks; git resolved by absolute `PATH` entry |
| `hooks/` | Git shims + `tab_pendencias_reminder.py` (SessionStart + UserPromptSubmit adapter, routed by event) |
| `checks/` | Core checks used by `todo_audit` |
| `casa/` | Opt-in checks of the `casa` profile |
| `ci/` | Guards (`stdlib_imports`, `no_real_fixtures`) + shim smoke test |

**Residual INBOX** is an **exception queue**, not the normal discovery queue. The normal
path for new work is `todo_intake.py` (via the `--add` skill or the CLI). See
ADR 0002 (intake state machine and INBOX as an exception queue), which belongs to the
standalone project and is not shipped in this package, and
[`../references/frescor-da-tabela.md`](../references/frescor-da-tabela.md).

**Canonical file order (LAYOUT-1, since 2026-08-19):** title -> preamble ->
`## INBOX` -> optional prose -> **table** -> **EOF right after the table**. The INBOX
moved to BEFORE the table; nothing comes after it. A **legacy** file (INBOX after the
table) stays **valid for reading**, with a warning (`todo_lib.legacy_layout_warning`);
writing and creation always use the new order. To convert:

```bash
python3 tools/todo_migrate_inbox.py --check   # exit 2 = legacy
python3 tools/todo_migrate_inbox.py --apply   # idempotent, byte-preserving
```

## Post-commit warning (freshness)

In `post-commit` (already after the commit, so it **never blocks**), it warns in two
cases, and only when there is an actionable gap (silent otherwise):

1. The commit **touched code but cited no ID** from `TODO.md`: it suggests citing the
   ID (e.g., `V-12`) in the message, to track the status. It bootstraps the habit.
2. The commit **cites an ID whose Status is still "Pendente" / "Em andamento"**: it reminds
   you to update the Status (implementation delivered, "Pendente verificação"; "Concluído"
   when the branch CI closes green).

It never edits `TODO.md` and never aborts the commit. It writes one line to
`.git/todo-freshness.log` (local, not versioned) to **measure adherence** before any
automation; Layer 2 only scales with evidence, never on readiness.

## Sync, health and signals (offline scripts, no LLM)

Local and **deterministic** scripts (Python stdlib). The "mechanical half" of freshness;
`--reorder` (ordering judgment) and the judgment of `--add` stay in the skill / agent:

- **`python3 tools/todo_sync.py`**: reads the commits since the last sync
  (`.git/todo-sync-ref`), finds the cited IDs, and proposes advancing items
  `⏳ Pendente`/`🔄 Em andamento` to `🔍 Pendente verificação` (NEVER `✅`;
  never reorders). By default it **only proposes**; `--apply` writes. It preserves the
  rest of the line and the EOL (CRLF/LF), and ignores malformed lines. `--since <ref>`
  forces a window.
- **`python3 tools/todo_health.py`**: report of items stuck in `🔍`, residual/classifiable
  INBOX count, adherence to citing IDs, and the `TAB_*` lines (via
  `session_signals.collect_signals`).
- **`python3 tools/session_signals.py`**: read-only engine for the signals
  (`TAB_TODO_CREATE_REQUIRED`, `TAB_STATUS_SYNC_RECOMMENDED`,
  `TAB_TRIAGE_REQUIRED`, `TAB_CONCURRENT_INBOX_PRESENT`,
  `TAB_LEADER_DECISION_AGED`, `TAB_VERIFICATION_AGING`,
  `TAB_INTAKE_RECOVERY_REQUIRED`). Contract:
  [`../references/sinais-de-frescor.md`](../references/sinais-de-frescor.md).
  Session adapter: `hooks/tab_pendencias_reminder.py` (fail-open, exit 0).
  Wired to **SessionStart** and **UserPromptSubmit**, with routing: each
  signal goes out in **only one** of the two events (`SIGNALS_BY_EVENT`), and the per-turn
  event still deduplicates by `session_id`. Signal-to-event table in
  [`../references/sinais-de-frescor.md`](../references/sinais-de-frescor.md).

They can be run by hand, by alias, by hook, or by a local scheduler
(systemd/launchd/Task Scheduler).

**Repository that cannot be verified (since 2.3.14):** a `.git` that the gate cannot read
safely (reftable refs, objects outside the repository, a `.git` that is a link, another
user's repository) stops `todo_sync.py` and `todo_health.py`, as well as `todo_audit.py`
and `todo_fix.py`, with exit code 1 and nothing written:
`Repositorio git nao pode ser verificado com seguranca: nao verificavel: <reason>.`
The session adapter emits no signal there. Reasons and fixes are on the wiki page of the
skill ([Skill-tab_pendencias](https://github.com/petrinhu/bigtech_plugin/wiki/Skill-tab_pendencias)).

## Intake and drain (`todo_intake.py`)

```sh
# Local candidate (dry-run)
python3 tools/todo_intake.py --todo TODO.md \
  --candidate-id cand-1 --item-id F-12 \
  --description "..." --source agent --fields-complete --local

# Persist
python3 tools/todo_intake.py --todo TODO.md ... --apply

# Drain residual INBOX
python3 tools/todo_intake.py --drain --todo TODO.md
python3 tools/todo_intake.py --drain --todo TODO.md --apply --judgments-json path.json
```

Cascade (first match wins): DUPLICATE → NEEDS_TRIAGE →
NEEDS_LEADER_DECISION → FULL (foundation) → LOCAL (L0) → SCOPED → FULL (default).
Judgment flags come from the caller (skill/agent); the core **does not** infer
prose. Apply acquires `TodoWriteLock`. A `[hub] derived=true` hub refuses apply.
Agentic bridge: `intake_agent_bridge.py`. WSJF: `wsjf.py` (top before score;
L0/SCOPED skip the ceremony WSJF when the path does not reorder). Bus:
`bus_contract.py` + [`../references/bus-versus-inbox.md`](../references/bus-versus-inbox.md).

## Write-ahead intake journal (`intake_journal.py`, TAB-ADD-000)

**Durable and cheap** capture of a candidate for a `TODO.md` item, written ATOMICALLY to
disk **before** any agentic classification that might end in a persistent change to the
table. It closes the window between "the discovery was understood" and "the discovery was
persisted" -- if the session dies in that window, the discovery vanishes silently without
this journal. It implements the mechanical half described in ADR-0002, section (c)/T2.

```python
import intake_journal as J

path = J.write_candidate(
    J.new_candidate_id(), source="agent",
    description="testes cobrem X mas não Y", source_item="V-12")
# ... after integrating and VALIDATING the integration in TODO.md ...
J.mark_done(J.journal_dir_for(), candidate_id)
```

- **Where it lives**: `<git-common-dir>/tab-pendencias/intake-journal/`, read from the
  git folder on disk by `git_cru`, without running git (never `.git` as a physical directory -- in a
  `git worktree`, `.git` is a FILE that points to the main repo). It stays outside
  `TODO.md`, outside versioning, and is **shared** among all worktrees of the same repository.
- **Minimal record** (JSON, one file per candidate): `candidate_id`,
  `created_at`/`updated_at`, `source` (`user|bus|agent|audit|test`),
  `description` (sanitized, see below), `source_item`, `state`
  (`NEW`/`DONE`).
- **File name**: `candidate_id` never becomes a file name without
  `sanitize_filename_component` -- it removes the characters forbidden on Windows
  (`< > : " / \ | ? *` and control characters), trims space/dot at the ends, avoids reserved
  device names (`CON`, `COM1`..`9`, `LPT1`..`9`), and adds a hash suffix of the original
  `candidate_id` so two IDs that sanitize the same never collide on disk.
- **Lifecycle**: `write_candidate` writes `state=NEW`; after the integration is persisted and
  validated, `mark_done` (keeps the file on disk, `state=DONE`) or `remove_candidate`
  (deletes it) -- both idempotent (calling again is not an error, it just returns `False`).
- **Orphan recovery**: `list_orphans` lists every record with `state != DONE`;
  `recover_orphans(journal_dir, todo_text=...)` resolves each orphan against the current
  `TODO.md` text by exact-ID mechanical dedup -- if the `candidate_id` already appears there
  (contract: whoever integrates writes the `candidate_id` into a recoverable marker on the
  line), it marks `DONE` without creating anything; otherwise it stays pending with no side
  effect. Running it twice in a row never duplicates (the only possible write is
  `mark_done`, which is already idempotent).
- **Corrupted or partial journal never breaks reading**: `list_corrupted` reports an
  unreadable `*.json` file separately from `list_orphans` (which never does `mark_done`
  blindly on something it could not interpret); a temporary file from an interrupted atomic
  write (`*.tmp`) is ignored, since it lacks the `.json` extension.
- **Secrets never enter the journal**: `redact_secrets` filters `description` (AWS key,
  PEM private-key block, `senha=`/`token=`/`api_key=` assignment, bearer token, JWT) before
  writing -- best-effort, defense in depth; it does not replace human review or a dedicated
  scanner.
- **Boundary:** this module only offers capture and recovery. Whoever classifies and
  integrates is `todo_intake.py` (`--add` / `--drain`, ADR-0002).

Minimal diagnostic CLI (read-only, never mutates `TODO.md`):

```sh
python3 tools/intake_journal.py --list-orphans [--journal-dir <caminho>]
```

Since 2.3.14, `--journal-dir` accepts only a repository's own journal
(`<git-common-dir>/tab-pendencias/intake-journal`). Any other folder exits with code 1 and
nothing is read: `intake_journal: journal_dir fora de tab-pendencias/intake-journal: '<path>'`,
or `intake_journal: journal sem repositorio verificavel (<reason>)`.

## How to enable

The files are `hooks/post-commit` (POSIX shim) + `todo_freshness.py`
(logic, stdlib only). Choose a mode:

### Per project (recommended)

Versions the hook together with the repo and also works in the agents' worktrees. The shim
(`post-commit`) looks for `todo_freshness.py` **one level up** from where it lives (same
monorepo layout as `tools/hooks/` + `tools/` described above), and `todo_freshness.py` in
turn needs `todo_lib.py` (and its gates `git_cru.py`, `es_confinada.py`, `es_confinada_win.py`) in the **same folder** as it -- that is why the Python scripts go in
`.githooks/` and only the shims in `.githooks/hooks/` (not both together in the same folder):

```sh
mkdir -p .githooks/hooks
cp tools/hooks/post-commit tools/hooks/_chain.sh .githooks/hooks/
cp tools/todo_freshness.py tools/todo_lib.py tools/git_cru.py tools/es_confinada.py tools/es_confinada_win.py .githooks/
chmod +x .githooks/hooks/post-commit    # Unix; on Windows the exec bit does not matter
git config core.hooksPath .githooks/hooks
```

### Global (all repositories on the machine)

Applies to every repo; it is a **silent no-op** where there is no `TODO.md`.

**HOOKSRC-1 (mandatory):** the **live** hooks (global or per-user `core.hooksPath`) must
point to a **PUBLISHED** install -- typically the **pinned submodule** (gitlink of a tag/`vX.Y.Z`
already tested) in the consuming repository, **never** to the development checkout of this
product. If `core.hooksPath` points to the dev tree, code not yet committed runs on every
commit by the leader in any project on the machine.

```sh
# CORRECT: path of the published install / pinned submodule in the consumer
git config --global core.hooksPath /caminho/para/submodulo-pinado/tools/hooks

# WRONG: development checkout of this repo (do not do this)
# git config --global core.hooksPath /caminho/para/clone-dev/tab_pendencias/tools/hooks
```

Accepted cost: a hook change only takes effect after publishing and **advancing the pin**
of the submodule. Do not change the machine's global symlink without an explicit order from
the leader. Check the submodule pin by hand: `git ls-tree HEAD <caminho>` in the superproject,
compared with `git ls-remote --tags <url>`.

## Coexistence with local hooks (chaining)

A global `core.hooksPath` would normally **shadow** each repo's own `.git/hooks/`, silently
disabling git-lfs, the pre-commit framework, husky, etc. To avoid that, `hooks/` ships
**pass-through shims** (`pre-commit`, `prepare-commit-msg`, `commit-msg`, `post-checkout`,
`post-merge`, `pre-push`) that **delegate to the repo's local hook** (`.git/hooks/<name>`,
resolved via `git rev-parse --git-common-dir`, through `_chain.sh`). `post-commit` runs the
freshness warning **and then** chains to the local one.

Result: the freshness warning applies in every repo **and** the local hooks keep working.
Hooks that **block** (e.g., a `pre-commit` that fails) keep blocking: `exec` preserves args,
stdin and exit code. Repos that already define their own `core.hooksPath` (e.g., husky)
ignore the global one and stay as they are.

## Anti-mdash exception of this repository (MDASH-2)

The typographic dash (U+2014) is the canonical empty cell of the schema. This repo versions
the marker [`.tab_pendencias.allow_emdash`](../.tab_pendencias.allow_emdash) at the root.
**Checklist for the consumer of the `no_mdash` hook (the user's global hook):** exempt paths
whose repository basename is `tab_pendencias`, or that contain this marker at the root. The
protection stays in all other projects.

## Per-repository opt-in of the dash gate (`no_mdash_staged.py`)

The pre-commit gate `hooks/no_mdash_staged.py` scans only user-facing staged files. A
repository can declare more of its public documents with an opt-in file:

- **Name and location:** `.no_mdash.json` at the root of the repository (the top folder
  that holds `.git`). It is not read from the home folder or from any shared place.
- **Format:** `{"publico": ["docs/api-conventions.md", "docs/guia/"]}`. Each entry is a path
  relative to the root.
- **Folder rule:** an entry ending in `/` covers the whole folder; without the trailing
  slash it covers only that exact file. `docs/guia/` does not match `docs/guia.md` or
  `docs/guiaextra/`.
- **Scope limit:** the opt-in applies only to documents (`.md`, `.txt`, `.html`, `.htm`,
  `.xhtml`). Code never becomes public through it.
- **Entries with `..`** are refused. The file is then ignored and the warning names it.
- **Missing file (the default):** nothing changes. The default rule applies, as before the
  opt-in existed: the same files are scanned, the same exit code is returned, and the same
  counter line is printed. No warning is printed. The opt-in is an addition, never a
  requirement.
- **Invalid JSON or wrong format:** the default rule applies and stderr names the file.
- **Refused file (since 2.3.14):** a `.no_mdash.json` that is a link, a FIFO or a hard link,
  is larger than 64 KiB, belongs to another user or is not UTF-8 blocks the commit (exit 1)
  with a `RECUSADO` line; the default rule is not used in its place.
- **Fail-closed cases (since 2.3.14):** the gate also blocks the commit (exit 1) when git is
  not found in an absolute `PATH` entry (`git nao encontrado por caminho absoluto no PATH`;
  before, a missing git let the commit pass) and when the repository cannot be verified
  (`repositorio nao verificavel (<reason>)`). Outside any git repository it still passes, with
  a warning.
- **Listing of excluded files:** when no staged file was scanned, the gate prints on stdout,
  after the counter line, the staged files it left outside the gate with the reason (up to
  20 lines, then `+N`). Control characters in a path (a newline, for example) are shown
  escaped, and the listing prints only paths and reasons, never file content. This output is
  additive: the exit code and the counter line do not change.

## Cross-platform

- **Python >= 3.11** (official floor, `pyproject.toml` / PYFLOOR-2). Since 2.3.14 an older
  Python stops every tool with an `ImportError` (`typing.Self`): the dash gate then blocks
  every commit, and the post-commit warning fails after the commit.
- **Linux / macOS:** native `sh` runs the shim; `python3` does the work.
- **Windows:** requires Git for Windows (brings the `bash` that runs `#!/bin/sh` hooks)
  and `python`/`python3` on the PATH. The shim tries `python3` and then `python`.
- **git lookup (since 2.3.14, every OS):** only absolute `PATH` entries count; the current
  folder and the repository never do, so a `git.exe` left in a project is never run.
- **Windows state and temporary folders (since 2.3.14):** only inside the user profile.
  A `TEMP` outside it (such as `C:\Temp`) is refused with reason `modo`.
- The output is plain text (no emoji) and stderr is reconfigured to UTF-8 with
  `errors="replace"`, so it does not break on a console with a legacy encoding.
- No external dependencies (stdlib only). Where there is no Python, the shim exits with
  code 0 and does not get in the way of the commit.

## Local equivalents of the other layers (reference)

- **Local Layer 3** (unattended periodic cleanup): the OS's native scheduler with a portable
  Python payload: `systemd --user` timer (Linux), `launchd` (macOS), Task Scheduler
  (Windows), or `cron`. Only needed in the rare case "run even without a commit or session";
  it does only mechanical housekeeping, **does not** reorder.
- **Local Layer 4** (offline source of truth): `git-bug` (issues stored in git refs, no
  server) instead of GitHub Issues.

## Concurrency and `--fix` writes (`todo_fix.py`)

- **Dry-run** (without `--apply`): read-only; it does **not** request the lock.
- **`--apply`**: acquires `TodoWriteLock` (`todo_lock.py`, the same lock as intake/drain)
  **before** re-checking that the working tree is clean and writing. It serializes two
  `--fix --apply` runs on the same TODO (FIX-RISCO-A/B). Default timeout 10s; a lock failure
  = exit 1, nothing written. Reentrant on the same thread.
- **Atomic write**: temp file in the same dir + `os.replace` + generic `OSError` handling
  (includes `PermissionError`). Residual **FIX-RISCO-C**: on Windows, `os.replace`/MoveFileEx
  may refuse a destination with the read-only attribute; the CI matrix does **not** exercise
  that real platform path -- the suite covers the generic handling via a mock of
  `os.replace` (`test_apply_interrupcao_no_replace_*`,
  `test_apply_oserror_generico_permission_error`). On POSIX, the 0o444 bits on the target file
  do **not** block rename (only the directory needs write permission).

## Tests

```sh
cd /caminho/para/este/clone && python3 -m pytest tests/ -q
```

## Local pre-CI (TST-T15)

`scripts/preci.sh`, at the repo root, runs locally -- in the same order as the jobs of
`.github/workflows/ci.yml` -- everything that can be reproduced outside GitHub Actions
(pytest, `shellcheck` + shim smoke test, `markdownlint-cli2`, `gitleaks`, the guards in
`tools/ci/`), so the red does not show up only on the server. Full detail, declared
differences vs. the CI, and the exit code contract are in `TESTES.md` (TST-T15).

**Cross-platform:** it is POSIX `sh`, same family as the shims above (documented degradation,
not a hidden assumption, D-11/ADR-1 section (e)) -- runs natively on Linux/macOS; on Windows it
requires Git for Windows or WSL (the same shell the shims already require). The `shellcheck`
and shim smoke steps are already Linux-only inside `ci.yml` itself (job
`shellcheck-and-smoke`); this script adds no new degradation, it only inherits the one that
already exists.

```sh
cd /caminho/para/este/clone && sh scripts/preci.sh
```

## License

Apache-2.0 (see NOTICE at the plugin root).
