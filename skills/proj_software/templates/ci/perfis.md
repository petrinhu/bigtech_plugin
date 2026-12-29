# Minimal CI: how to use it, and what changes per kind of project

`ci.yml` and `ci_modo.py` work as they are for a small Python project. The CI tests only what
changed since the last commit that passed; in doubt, it tests everything. The rule behind it is in
the testing manual (`TESTES.md`, section T15).

## Copy it in 3 steps

1. Copy `ci.yml` and `secrets.yml` to `.github/workflows/` (keep the names) and `ci_modo.py` to
   `.github/`.
2. Adjust the values below and the steps of your profile.
3. Open a PR, see `final` and `protecao` green, and make these two the required checks of `main`.

Before the first run:

- **The main branch has another name?** Change `main` in the two `branches:` of `ci.yml`.
- **Another Python?** It is fixed at 3.13, in `python-version` of `testes` and `fechamento`.
- **Project in a subfolder?** Add `working-directory:` to the steps of `testes` and `fechamento`,
  and write the patterns from the root of the repository (`app/tests/**/test_*.py`).
- **Lint and type check?** They are more steps in the job `testes`, before the tests.
- **No dependencies at all?** Delete the job `cve` and the `schedule:` block, and take `cve` out of
  `needs` in `final` and out of `TRABALHOS`.
- **Only `pyproject.toml`, no `requirements*.txt`?** The CI installs only `pytest`. Add
  `pip install -e .` to the jobs `testes` and `fechamento`, or the tests fail for lack of packages.
- **PR opened before the CI existed?** Bring `main` into its branch, or `modo` fails: the script is
  not there yet.
- **Old secret in the history?** `protecao` reads every branch and commit, so it stays red. Revoke
  the secret first; then put the fingerprint gitleaks shows in `.gitleaksignore`.

## The values at the top of `ci_modo.py`

| Value | What it says | Default |
|---|---|---|
| `FORA` | Paths that no test reads. Check first: `git grep -n TODO.md`, outside the texts | `TODO.md` |
| `CVE` | Paths that call for the CVE check in a PR | `.github/`, dependency files, images |
| `TUDO` | Paths that force every test | the ones in `CVE`, build and test configuration |
| `TESTES` | Test files | `tests/**/test_*.py` |
| `SELECIONA` | `False`: any code runs the suite. `True`: only the tests that cite what changed | `False` |

**No second system to prove?** Do the three together: delete the job `fechamento`, take it out of
`needs` in `final`, and set `TEM_FECHAMENTO = False`. If one is missing, `final` fails and says so.

A text (`.md`, or a text or image in `docs/`) runs nothing only when no test and no code cites its
name or its folder, and no test or test helper cites its suffix. So a `README.md` cited in
`pyproject.toml` makes the suite run: that is on purpose. **What the script cannot see:** a test, or
a script it calls, that walks the whole repository without naming folder or suffix, and a doctest
inside a text. If the project has one, put those texts in `TUDO`. The same goes for a test that
follows the links of an index (such as `SUMARIO.md`): the script sees the index, not the linked
file, so declare the linked files in `TUDO`.

## When the CVE check runs

- **PR:** only when the PR changes something in `CVE`. **Main:** on every push that is not text only.
- **Always:** on a tag, on a manual run and once a day. In doubt, it runs. Its result is never reused.
- The daily run fires only on the default branch, and does no tests, so it proves none. In a public
  repository GitHub turns it off after 60 days without activity.
- **On main, the comparison is with the last green push**, not with the previous one, and the check
  also runs while the last daily run is not green: a text pushed after a red run never skips it.
- In a private repository each job is billed rounded up to 1 min, so the daily run costs about
  120 min a month; if that is too much, make the `cron` weekly.
- With `uv.lock`, the lock is audited: it is what gets installed. A `requirements*.txt` is audited as
  it is. Only without them the step audits `pyproject.toml`, in the newest versions that satisfy it.
- The step fails when there are dependencies and it audited none. It only knows Python: a project
  that mixes languages has to add the other audit, because the Python one alone makes it green.

**Accepting a flaw for a while.** One entry per flaw, with the reason and an end date; after the date
the check fails again. Never a wildcard, nor a whole package: that also accepts the flaws still to
come. `pip-audit` has no end date of its own, so the step gives it one:

```bash
aceitas=()
if [ "$(date -u +%F)" \< 2030-01-31 ]; then aceitas+=(--ignore-vuln GHSA-xxxx-xxxx-xxxx); fi # reason
pipx run pip-audit==2.10.1 -r "./$f" "${aceitas[@]}" # and in the other two calls
```

With `osv-scanner` 2.7.1 or newer, in the `osv-scanner.toml` beside the lock (before, the key is
`ignoreUntil`). It takes an empty answer of the service as "no known flaw": scan a package with a
known flaw in the same run, and fail when it is not found.

```toml
IgnoredVulns = [ # one line per flaw
  {id = "GHSA-xxxx-xxxx-xxxx", effectiveUntil = 2030-01-31, reason = "x 1.2, development only; no fix yet"},
]
```

## What changes per profile

| Profile | `testes` | `fechamento` | `SELECIONA` | CVE |
|---|---|---|---|---|
| Small Python | `pytest`, with the list when there is one | none, or the second system the project delivers | `False` | `pip-audit` |
| C++/Qt | container of one distribution pinned by digest, CMake and Ninja with `ccache`, `ctest` with `QT_QPA_PLATFORM=offscreen` | the other distributions and Windows, if the project delivers them | `False`; by CMake target only when the suite passes 10 min | only with vcpkg, conan or third-party code in the tree |
| Web PHP/TypeScript | type check, Vitest, PHPUnit | browser tests | `False` | `npm audit --audit-level=high`, `composer audit --locked` |
| Book with tools | `pytest` with the list, or `node --test` | none | `True`: the tests read the text itself | depends on the tool |

- **Python with `uv.lock`:** install with `uv sync --frozen`. **With poetry:** change the CVE step too.
- **Qt in Python:** install the system libraries of Qt (such as `libegl1`) and set
  `QT_QPA_PLATFORM: offscreen` in the job `testes`.
- **C++/Qt:** in the job `testes`, add `container: <image>@sha256:<digest>`. Set `TESTES` to
  `("tests/**/*.cpp",)`. Ignore the list: with `SELECIONA = False` the answer is always all or nothing. Add the
  compiler cache below.
- **Web:** `TESTES = ("**/*.test.ts", "tests/**/*Test.php")`. To run only the affected tests, pass
  `needs.modo.outputs.base` through `env:` as `BASE`, add `fetch-depth: 0` to the checkout and use
  `npx vitest run ${BASE:+--changed "$BASE"}`; empty runs everything. It follows imports only: data
  that a test reads from disk goes in `TUDO`. Screenshot tests stay out of this model.
- **Book with `node --test`:** `TESTES = ("tests/**/*.test.mjs",)`, and in the script replace
  `python -m pytest -q -rs "${lista[@]}"` with `node --test "${lista[@]}"`. Keep the quotes.

### C++/Qt: the compiler cache

**A merge that reuses the proof writes no cache.** GitHub lets a PR read only its own cache and the one
of the default branch. After such a merge `testes` compiles nothing on `main`, so without the job
`cache` the first run of every PR compiles from zero.

In the job `testes`, with `CCACHE_DIR: /tmp/ccache` in `env:`. The restore goes before the
configuration; the other two go after the build, so that a red test does not throw the cache away:

```yaml
      - uses: actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          path: /tmp/ccache
          key: ccache-testes-${{ github.run_id }}
          restore-keys: ccache-testes-
      # configure and build here, with -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
      - uses: actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          path: /tmp/ccache
          key: ccache-testes-${{ github.run_id }}
      - name: Compiler cache for the job `cache`
        if: github.event_name == 'pull_request'
        continue-on-error: true # it only saves time
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with: {name: ccache, path: /tmp/ccache, retention-days: 7, compression-level: 0, overwrite: true}
```

A new job, which copies the cache of the proven run to `main` and compiles nothing:

```yaml
  cache:
    needs: modo
    if: github.ref == 'refs/heads/main' && github.event_name == 'push' && needs.modo.outputs.testes == 'false'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    continue-on-error: true # its failure must not void the proof of the run
    permissions: {actions: read}
    steps:
      - id: baixar
        env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
          BASE: ${{ needs.modo.outputs.base }} # the proven commit
        run: |
          rodada=$(gh api "repos/$GH_REPO/actions/artifacts?name=ccache&per_page=100" --jq '
            [.artifacts[] | select(.expired | not) | .workflow_run
             | select(.head_sha == env.BASE and .head_repository_id == .repository_id) | .id][0] // empty')
          echo "proven commit $BASE, run with its cache: ${rodada:-none}" | tee -a "$GITHUB_STEP_SUMMARY"
          [ -n "$rodada" ] || exit 0
          gh run download "$rodada" --name ccache --dir /tmp/ccache
          echo "rodada=$rodada" >> "$GITHUB_OUTPUT"
      - if: steps.baixar.outputs.rodada
        uses: actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          path: /tmp/ccache
          key: ccache-testes-${{ steps.baixar.outputs.rodada }}
```

- **Keep the fork check** (`.head_repository_id == .repository_id`). A PR from a fork runs the
  workflow that the fork wrote, so it can put anything in the artifact. Without the check, objects
  made by a stranger would enter the cache of `main` and the builds of everyone.
- **Leave `cache` out of `needs` in `final`.** It is the one exception to the rule below: it proves
  nothing, it only saves time. No test may be skipped because of a cache.
- **Same path and same compressor in both jobs**, or the cache is not found: in a container, install
  `zstd`, which the runner already has.
- **Several distributions:** one key per distribution, and no name that starts another one
  (`ubuntu-` also finds `ubuntu-gcc-14-`). Save the ones of `fechamento` only on `main`: GitHub keeps
  10 GB per repository.
- GitHub deletes a cache that nobody reads for 7 days: after a longer pause, the first PR compiles
  from zero.

## Rules that the profile does not change

- The job is called `testes`. The proof is looked up by that name; a matrix `testes (x)` also works.
- `ci.yml`, `secrets.yml` and `ci_modo.py` go together: copy the three when you update. The output `testes` is `false`
  when no test is needed, and never empty. If it is missing, everything runs and `final` fails.
- Never write `${{ }}` inside `run:`. The list has file names chosen by whoever opens the PR.
- Every checkout keeps the `ref:` line. Without it, the run proves a tree that nobody committed.
- **Limit:** whoever can write to the repository can still forge a proof, for example with a weaker
  `ci.yml` in another branch. The CI protects against mistakes, not against a hostile collaborator.
- `final` does not wait for `protecao`: create a tag only on a commit where both are green. A private
  repository on a free plan has no branch protection: check both before a merge too.
- A new job goes into `needs` of `final`, and there it has to pass.
- **Repository with an encrypted part:** in the cloud run only secrets, the proof that the part is
  encrypted and CVE. Never give the cloud the key.
- **Repository with personal data gets no cloud CI.** Use a local check, under the same rules.
- **Suite with several layers** (slow, per system): follow `scripts/ci_reuso.py` of this plugin.
