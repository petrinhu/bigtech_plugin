# `--audit` and `--fix` (integrity engines for the table)

> Operational reference moved from `SKILL.md` on 21/08/2026 to reduce the
> context loaded on each skill invocation. `SKILL.md` keeps the prohibitions,
> the gates and the exit codes; the catalog and the flags are here.
> Boundary between the generic core and the house conventions:
> `docs/adr/0001-fronteira-nucleo-generico-e-convencoes-da-casa.md` (ADR of the standalone repository, outside this package).

## `--audit` (`tools/todo_audit.py`)

Structural audit engine for the `TODO.md` itself (`tools/todo_audit.py`, generic core layer, decision in
`docs/adr/0001-fronteira-nucleo-generico-e-convencoes-da-casa.md` (ADR of the standalone repository, outside this package)):
runs offline, with no LLM or network, and orchestrates no agent. It runs on demand; **it is not** part of the automatic
injection of tests and audits above (that one covers the *planning* of the project that uses the skill; `--audit` covers the
*integrity of the table itself*).

- **Always read-only.** No code path opens the `TODO.md` in write mode, nor changes git state. The only
  possible write is that of `--output` (an optional report in a separate file), which is blocked with an error (`exit 1`) if the path
  resolves to inside the audited repository.
- **`--todo <path>`**: audits a file outside the current repository (it does not
  need to be in the `cwd` nor in the same git repository as the caller). Fixed restriction: the file must be named
  exactly `TODO.md` (same convention as `todo_lib.find_todo`); any other name exits with `exit 1` and a message
  explaining the restriction. Without the flag, the behavior is the same as always: automatic discovery from the `cwd`, which must be a
  git repository.
- **`--profile core|casa`** and the file `.tab_pendencias.ini` at the root of the audited repo (section `[profile]`, key `name = casa`):
  the `core` profile is the default (absence of the file or of the key); `--profile` on the command line overrides the
  file for a one-off run. Config is read with the stdlib `configparser` (D-9/D-10 -- INI, a historical choice; official Python floor >= 3.11, PYFLOOR-2).
  **The casa layer is additive, never substitutive**: under `casa` the 14 core checks run **plus** the 3 casa checks (17 in total); whoever does not
  enable `casa` loses no core check, they only do not get the 3 extras. Measured live: under `core`
  (default), the 11 core checks run and each check with `profile = casa` is **declared as not run** in the engine's warnings
  (`"CHK-12 (convencao da casa) nao executado -- perfil ativo = core. Habilite com --profile casa ou .tab_pendencias.ini
  [profile] name = casa."`, one per skipped check) -- never silenced. Under
  `--profile casa`, the 14 checks run and no skipped-check warning
  appears.
- **`--max-per-check N`** (default 5; `N<=0` = no limit): samples at most N
  findings per check in the printed report. CRÍTICO findings are **never
  truncated**; the cut applies only to IMPORTANTE/COSMÉTICO, and what was left out is always counted and declared in the check's own section (never just
  discarded -- "no silent caps").
- **`--output <file>`**: also writes the report to that file (in addition to printing it to the terminal). It must never resolve to inside the audited repository
  (it aborts with `exit 1` if it points there); use a scratchpad path.
- **`-v` / `--verbose`**: adds the full traceback when a check or the reading of the `TODO.md` fails (default: only the type and message of the exception).
- **Exit codes** (fixed; no check invents a new one): `0` = successful run and zero
  findings; `1` = execution error (not a git repository when required, a repository that cannot be verified (since 2.3.14), unreadable `TODO.md`, invalid or unknown flag); `2` = successful run with 1+ findings, **of
  any severity, including COSMÉTICO only**. This is what allows using
  `--audit` in automation/CI: a pipeline that wants to tolerate cosmetic findings filters by severity inside the report, not by the exit code.
- **Catalog of checks today** (14 core + 3 casa = 17 registered;
  the severity indicated is the registry default -- some checks emit findings with a different severity depending on the concrete case, for example `CHK-08` covers both COSMÉTICO and IMPORTANTE). The `Profile`
  column says whether the check always runs (`core`) or only when `casa` is enabled:

  | Check | Title | Severity (default) | Profile |
  |---|---|---|---|
  | `CHK-01` | ID duplicado | CRÍTICO | core |
  | `CHK-02` | nº de células ≠ cabeçalho (diagnóstico) | CRÍTICO | core |
  | `CHK-03` | Tabela fragmentada + span da canônica | CRÍTICO | core |
  | `CHK-04` | ncols divergente entre tabelas ID+Status | CRÍTICO | core |
  | `CHK-05` | Pré-requisito citando ID inexistente | IMPORTANTE | core |
  | `CHK-06` | Ciclo de dependência | CRÍTICO | core |
  | `CHK-07` | Onda inconsistente com a dependência | IMPORTANTE | core |
  | `CHK-08` | Status fora do vocabulário canônico | IMPORTANTE | core |
  | `CHK-09` | Claims obsoletas na Descrição (contra o git real) | IMPORTANTE | core |
  | `CHK-10` | Proposta do `todo_sync.py` (sem `--apply`) anexada | COSMÉTICO | core |
  | `CHK-11` | Reconciliação de contagem (`todo_health`) | CRÍTICO | core |
  | `CHK-19` | Mais de uma tabela no arquivo | CRÍTICO / IMPORTANTE | core |
  | `CHK-20` | Linha em branco dentro da tabela | IMPORTANTE | core |
  | `CHK-21` | Tabela de checklist fora do TODO.md (projeto) | IMPORTANTE | core |
  | `CHK-12` | TST-*/AUD-* agendado antes do que cobre | CRÍTICO | **casa** |
  | `CHK-13` | INBOX: ID duplicado da tabela ou formato inválido | IMPORTANTE | **casa** |
  | `CHK-14` | Item de Wiki + doc para iniciante ausente na última onda | COSMÉTICO | **casa** |

  The 3 checks with the `casa` profile live in `tools/casa/chk_casa.py` (no longer empty) and implement, respectively, the
  inviolable order of test/audit (see "Tests and audits: floor and order" above), the hygiene of the INBOX section,
  and the house rule of a fixed Wiki+beginner-doc item as the last wave after the tag.

  Since 2.3.14, `CHK-09` never consults the remote: `git ls-remote` needs the remote URL, which
  lives in the repository's config, and the git gate does not read that config. A claim checked
  against the remote ("não pushado", "commit local", "está na branch X") therefore comes out as
  COSMÉTICO "não verificável" in any repository. Only a "não pushado"/"commit local" claim that
  cites, in backticks, a file already identical on the local main branch still comes out as
  possibly obsolete (offline evidence).

  Target (`--todo`) outside any resolvable git repository: `CHK-09`/`CHK-10`
  (the only ones that depend on `git`) degrade on their own per finding ("desconhecido"/erro), and the engine adds a single systemic warning
  explaining the common cause, instead of N loose findings without context. There, `CHK-21` scans
  the folder of the `TODO.md` on disk instead of the git index; past the scan caps (10,000 folders,
  1,000,000 entries or 50,000 `.md` files; since 2.3.14) it reports COSMÉTICO
  `CHK-21 nao verificavel (muitos)` and the rest of the audit runs.

## `--fix` (`tools/todo_fix.py`)

Engine of `--fix` (FIX-ENG, ADR-0001 section c, FIX-ESCOPO-2): applies **only** the
**two** mechanical, byte-preserving classes of the real scope --
`escapar_pipe_cru` (CHK-02) and `remover_fragmento_duplicado` (CHK-01) -- marked `[auto-fixável]` by the checks. Consolidating the table (CHK-03/04) and rewriting a claim (CHK-09) stay **outside** the auto-fix (they move lines in a third-party file).
Rule: audit never marks `fixable=True` without a corrector in the engine. **Never** changes `Status`, never reorders, never touches the repository's branch/commit.

- **The default is dry-run.** Without `--apply`, it only shows the plan (what it would do, with a
  diff of the lines involved) and never writes.
- **`--apply <class...>`**: applies only the named classes (`escapar_pipe_cru`,
  `remover_fragmento_duplicado`), or `--apply all` for all those detected
  in this run -- confirmation is always **separate per class**, never an implicit global "yes".
- **Mandatory precondition**: the working tree of the `TODO.md` must be clean (index equal to `HEAD` and the file equal to the index, compared by blob hash without running `git status`; since 2.3.14) before any
  `--apply`; a dirty working tree, or the absence of a resolvable git repository, aborts with `exit 1` without touching the file.
- **Writing is always atomic**: temporary file in the same directory, round-trip proof (untouched lines byte by byte) and
  proof of the item count BEFORE replacing the real file (`os.replace`); any failure in the proof or in the writing aborts without leaving the `TODO.md` touched.
- A correction marked `[auto-fixável]` by `--audit`, but whose exact position the fix engine cannot locate without ambiguity (for example, a raw pipe
  outside any *code span*), appears in the plan as **not applicable**, with the reason -- the engine never writes by guessing.
- Exit codes (D-6): `0` = nothing to fix; `1` = execution error (not a git repository, a repository that cannot be verified (since 2.3.14), unreadable `TODO.md`, dirty working tree when applying, write failure); `2` = 1+ correction available (shown in dry-run or applied).

Fixed rule: at the end of every `--audit`, suggest `--fix`, listing what it would do. The conversational hook (the automatic suggestion inside the `--audit` report) belongs to another slice; the engine (`todo_fix.build_plan`) already exposes the necessary hook.
