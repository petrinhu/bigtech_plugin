<!--
  docs/house sync
  origem: vault claudebrain / TESTES.md
  sync_date: 2026-12-28
  hmac_vault_sha256: d2051db629f100d56d3854b3e4ec114279980e2bc475109418222ed4d3a842b8
  transformacoes: T1=4 T2=0 T3a=0 T3=0 T4=0 T5=0 T6=2 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# Complete Guide to Testing, Quality and Auditing

> **Canonical copy** at the vault root. Stable version mirrored at TESTES.

## Cross-references

- Sibling manuals: [[CONTRACT]] · [[AGILE]] · [[AUDITORIAS]] · [[DEPLOY_CHECKLIST]]
- Hub: [[Standards]] · CLAUDE

---

> Reference catalog of tests and auditing for any AI agent or engineer,
> in **C · C++ · Python · Rust · Node.js/TypeScript** projects. What actually runs
> in a project follows the testing floor below.
> Adapt the paths and module names to the target project.

> **Command portability (OS-agnostic).** The installation commands use `dnf` (Fedora/RHEL) and `apt` (Debian/Ubuntu) as examples. Adapt to the system's package manager: `apt`, `dnf`, `pacman` or `zypper` on Linux; `brew` on macOS; `winget`, `choco` or `scoop` on Windows. Prefer cross-platform managers when available: `pip`/`uv`, `cargo` and `npm`/`pnpm` work the same on Windows, macOS and Linux. To detect a tool, use `command -v <tool>` on Unix or WSL, and `Get-Command <tool>` or `where <tool>` on Windows. On Windows, running Claude Code via WSL makes the Unix commands in this manual valid.

> **Missing tool.** Follow the rule in [[TOOLING]] (status legend): a general-purpose command-line tool may be installed with a notice; a library, project dependency, model, extension, browser and service only with the user's permission; never fail silently.

> **Testing floor (applies above any section of this manual).** Write tests only for product logic: no test that repeats what another test already proves, and no test of document wording. CI is the gate, once, after the push; without cloud CI, the selective pre-CI (T15) is the gate. No mutation testing, sabotage, audits, re-audits, twin-sweeps, reviewer question checklists, extra verification scripts or new local gates. Exception: security, privacy and irreversible deploy. A twin-sweep means hunting the same defect at other points after finding one. The T and A sections below are a catalog: they enter a project only when they test product logic, when they fall under the exception, or when the user asks. An audit of the exception runs once, without a re-audit; the fix for a finding is checked by the gate.

---

## T1  -  Unit Tests

**Objective:** verify that each module behaves as specified in isolation.

**Tool:** QtTest (built into Qt6) or Google Test.

**Acceptance criterion:** 0 failures; every new piece of product logic starts from a test seen failing beforehand.

---

## T2  -  Static Analysis

**Objective:** detect bugs, bad practices and security problems without running the code.

**Tools:** `cppcheck` + `clang-tidy`.

---

## T4  -  Dynamic Memory Analysis

**Objective:** detect memory leaks, invalid accesses and undefined behavior at runtime.

**Tools:** AddressSanitizer (ASan) + UndefinedBehaviorSanitizer (UBSan).

---

## T8  -  Secrets Verification

**Objective:** ensure that no credential, token or private key was committed to the repository.

**Tools:** `gitleaks` + `trufflehog`.

---

## T10  -  SQL Injection

**Objective:** verify that the SQLite queries are safe against SQL injection.

**Tool:** `sqlmap` + manual review of prepared statements.

---

## T12  -  CVE Search in Dependencies

**Objective:** identify known vulnerabilities (CVE) in the libraries used by the project.

**Tools:** `trivy` + `grype` + query to NVD/OSV.

---

## T14  -  Integration (Sandbox)

**Objective:** End-to-end validation against sources of truth (binary dumps).

---

## T15  -  Selective CI and Pre-CI

**Rule.** A check cannot cost more than the change it verifies. CI and pre-CI stop at the first error and show the time of each step, so you can see where to cut. The other manuals point to this section; change the rule only here.

- **Base.** Compare with the nearest ancestor commit on which the tests really ran and passed. On the main branch, the base is the last green commit of the main branch itself, never the pull request's commit. With no such commit, or on any doubt or API error, run everything and print the reason.
- **What runs.** The tests linked to the changed files by the import graph (in C++, by the CMake targets), plus the tests that cite a changed file in text. A path cited in a test's helper file counts as cited by the test. A test that reads files without citing them runs on every change that is not text only. Lint and formatting run only on the touched files, test files included. Everything runs when CI, build, test or release tooling, configuration, a dependency or the selector itself changes. T15.1 to T15.4 have the build, lint and test battery; the secret scan, the privacy gate and the CVE check (including the `audit` steps there) follow their own rules below.
- **Text only.** Text means Markdown and docs. Nothing is compiled or built. Only the secret scan, the privacy gate and the tests that read the changed text run, including tests that read files without citing them.
- **Platforms.** Each push proves the smallest useful set, by default one distribution. The full matrix runs at closing: manual run in full mode before the merge, push to the main branch, and tag. Pin container images by digest.
- **Reuse.** Only a complete green run (full matrix) of the same workflow on an identical tree, or one that differs only in text whose reader tests passed, replaces the run at the merge or the tag. Record its run id; the secret scan, the privacy gate, the text checks and the CVE check (by its own rule) still run. The same holds for a reopened pull request. In cloud CI, the proof is the tree of the tested commit, recomputed from git, never a label the run wrote about itself. On any doubt, everything runs.
- **Manual run by mode.** The default mode runs the smallest set; the full matrix must be asked for.
- **Concurrency.** A new push cancels the old run of the same pull request or working branch, never a run on the main branch, a tag or a deploy.
- **Do not cancel your own proof.** While a run of the pull request is going, do not push a review verdict or another text, and do not add a label that starts a run: wait for green and send them together. A push that fixes a real defect may cancel. Measured in one project in two days: 118 cancelled runs, 17% of its machine time.
- **One closing at a time.** Ask for the closing run only for the next pull request to merge, with its base refreshed just before. The first merge voids the proof of the others, and the machines are shared by every project of the account.
- **Cache.** Dependencies and `ccache` are kept between runs, keyed by the lock file.
- **Never skipped.** The secret scan and the privacy gate run every time, text included. The product's security and privacy tests run on every change that is not text only, even when the selection does not pick them. A final job fails if an expected job failed, was cancelled or was skipped.
- **Secret scan.** Read merge commits too: `LC_ALL=C gitleaks git --log-opts="--full-history --all --diff-merges=remerge"`. Without `--diff-merges=remerge`, what is written inside a merge commit (a solved conflict) is not read, and the result is "no leaks found". gitleaks 8.30.1 exits 0 when git breaks halfway, so make the step fail when the log has `stderr is not empty` or when zero commits were scanned. `LC_ALL=C` is needed because gitleaks tells a harmless git warning from an error by its English text. Remerge writes objects, so the repository cannot be mounted read-only. Known limit: a merge of three or more parents is not covered.
- **Dependency CVE check.** It runs on a branch only when a dependency, an image or the check itself changes; always on a tag and on every push to the main branch that is not text only; and once a day. Its result is never reused, because the vulnerability database changes without the code changing.
- **No waste.** No redundant test and no test of document wording. The self-test of a CI tool runs when that tool changes.
- **Without cloud CI.** The local pre-CI does this job, once, before publishing, under the same rules. It writes the SHA of its last green commit to a file outside git (`.git/preci-ultimo-verde`) and uses it as the base; without the file, everything runs. With cloud CI, it is optional.
- **Measured.** Text-only pull request: from about 10 min to 55 s. Push to the main branch of a tree already tested: from 48 min to 34 s, in a C++ library on 5 systems.
- **Template.** `skills/proj_software/templates/ci/` in the bigtech plugin, from version 2.6.0. Copy it instead of writing a workflow from scratch.

When a step fails, read the assertion before writing down the cause, and re-check a network failure twice before concluding. When the log confirms an environment failure (network, package server, CI runner, download timeout, external service), rerun only the failed jobs, without a new commit (`gh run rerun --failed <id>`). A test that timed out is not an environment failure until the log shows it.

### T15.0  Install required tools

Each stack requires a set of tools for the T15.X tests. Install them before first use; afterwards, only update when needed.

> **On Windows.** The cross-platform managers already cover Windows: `uv`/`pip` (Python), `cargo` (Rust) and `npm`/`pnpm` (Node) install the same way on Windows, macOS and Linux. Native equivalents when needed: Python, the `uv` installer (`powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`) or `pip`; Rust, `rustup-init.exe` or `winget install Rustlang.Rustup`; Node, `winget install OpenJS.NodeJS` or nvm-windows; system tools (cmake, clang, cppcheck), `winget`, `choco` or msys2. Alternative: running Claude Code via WSL makes the `apt` and `dnf` blocks of this T15.0 valid without translation.
If you run tests in a container, size RAM and the number of jobs (`-j`) by measuring the current machine, never by guessing; if the project needs another specification, ask the user.

**Python (uv):**
```bash
# uv (single manager; installs everything else via uv sync)
curl -LsSf https://astral.sh/uv/install.sh | sh
# Inside the project: ruff, mypy, pytest, bandit, import-linter, coverage
# come from [project.optional-dependencies].dev and install with:
uv sync --extra dev
```

**C++ / Qt:**
```bash
# Fedora
sudo dnf install cmake ninja-build clang clang-tools-extra cppcheck \
  qt6-qtbase-devel qt6-qttools-devel
# Debian/Ubuntu
sudo apt install cmake ninja-build clang clang-tidy clang-format cppcheck \
  qt6-base-dev qt6-tools-dev
```

**Rust:**
```bash
# Toolchain
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
# Components
rustup component add rustfmt clippy
cargo install cargo-audit
```

**Node/TypeScript:**
```bash
# Node 20+ (LTS)
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install nodejs
# Preferred package manager (pnpm)
npm install -g pnpm
# Inside the project: deps come from devDependencies
pnpm install
```

**Container (any stack).** Privileged commands: follow the user's rules for elevation and show the transaction before running it.
```bash
# Fedora
sudo dnf install docker
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"  # log out and back in afterwards
# Debian/Ubuntu
sudo apt install docker.io
```

**Where tests run.** A test without a window runs on the machine, including Qt widget tests with `QT_QPA_PLATFORM=offscreen`; a test that opens a window runs isolated, in a container or nested compositor.

### T15.1  Python (uv + pyproject)

Template for `scripts/preci.sh` at the repo root, run with `./scripts/preci.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail
TIMEFORMAT='   %0R s'

echo "== ruff check =="
time uv run ruff check src/ tests/

echo "== ruff format check =="
time uv run ruff format --check src/ tests/

echo "== mypy strict =="
time uv run mypy src/

echo "== import-linter (hex/clean arch) =="
time uv run lint-imports

echo "== bandit (high+) =="
time uv run bandit -r src/ -c bandit.yaml --severity-level medium

echo "== pytest unit =="
time uv run pytest -m unit -q --no-cov

echo "== build wheel + sdist =="
time uv build

echo "ALL GREEN"
```

### T15.2  C++ / Qt (CMake + Ninja)

In C++, the selection follows the CMake graph: ctest runs the targets that depend on the changed files, plus the other tests T15 requires. A change to CMakeLists, toolchain or preset counts as a build change. Full battery, in `scripts/preci.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail
TIMEFORMAT='   %0R s'
BUILD="${BUILD:?set BUILD outside the repo tree}"
THREADS="${THREADS:?set THREADS according to the user's hardware limits}"

echo "== clang-format check =="
time find src/ tests/ -name '*.cpp' -o -name '*.h' | xargs clang-format --dry-run -Werror

echo "== cmake configure (strict warnings) =="
time cmake -S . -B "$BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_CXX_FLAGS="-Wall -Wextra -Wpedantic -Werror -Wshadow -Wnull-dereference"

echo "== compile =="
time cmake --build "$BUILD" --parallel "$THREADS"

echo "== clang-tidy =="
time find src/ -name '*.cpp' -exec clang-tidy -p "$BUILD" {} +

echo "== cppcheck =="
time cppcheck --enable=all --inline-suppr --error-exitcode=1 --suppress=missingIncludeSystem src/

echo "== ctest =="
time ctest --test-dir "$BUILD" --output-on-failure

echo "ALL GREEN"
```

### T15.3  Rust (cargo)

```bash
#!/usr/bin/env bash
set -euo pipefail
TIMEFORMAT='   %0R s'
echo "== fmt =="
time cargo fmt --check
echo "== clippy =="
time cargo clippy --all-targets --all-features -- -D warnings
echo "== test =="
time cargo test --all-features
echo "== audit =="
time cargo audit
echo "ALL GREEN"
```

### T15.4  Node/TypeScript (pnpm/npm)

```bash
#!/usr/bin/env bash
set -euo pipefail
TIMEFORMAT='   %0R s'
echo "== type-check =="
time pnpm exec tsc --noEmit
echo "== lint =="
time pnpm exec eslint . --max-warnings 0
echo "== format =="
time pnpm exec prettier --check .
echo "== test =="
time pnpm test
echo "== audit =="
time pnpm audit --audit-level=high
echo "ALL GREEN"
```

---

> The A sections below are auditing outside the testing-floor exception: they run only when the user asks. The security, privacy and irreversible-deploy audit follows [[AUDITORIAS]] and [[DEPLOY_CHECKLIST]].

## A2  -  Architecture and Layer Audit

**Objective:** verify that no layer violates the architecture's dependency rules.

**Acceptance criterion (when requested):** zero critical violations (API in a widget, SQL in the domain).

---

## A3  -  UI/UX and Accessibility

**Objective:** verify visual quality, contrast, keyboard navigation and conformance with good practices.

---

## A10  -  Final Audit Report

**Objective:** consolidate all results into a single document with score, problems and patches.

**Deliverable (when requested):** document with an overall score (0-100), a summary of problems and unified patches.
