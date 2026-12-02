<!--
  docs/house sync
  origem: vault claudebrain / TESTES.md
  sync_date: 2026-12-02
  hmac_vault_sha256: dd97cea88d0a1e63be3733c1f949089ae9e100b0adc1109c62566fa099c06c9b
  transformacoes: T1=4 T2=0 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# Complete Guide to Testing, Quality and Auditing

> **Canonical copy** at the vault root. Stable version mirrored at [[Resources/Standards/TESTES]].

## Cross-references

- Sibling manuals: [[CONTRACT]] · [[AGILE]] · [[AUDITORIAS]] · [[DEPLOY_CHECKLIST]]
- Hub: [[Standards]] · [[CLAUDE]]

---

> Reference catalog of tests and auditing for any AI agent or engineer,
> in **C · C++ · Python · Rust · Node.js/TypeScript** projects. What actually runs
> in a project follows the testing floor below.
> Sections T1-T12 and A1-A10 cover C/C++/Qt. Sections T13-T15 and A11-A13 cover the other stacks.
> Adapt the paths and module names to the target project.

> **Command portability (OS-agnostic).** The installation commands use `dnf` (Fedora/RHEL) and `apt` (Debian/Ubuntu) as examples. Adapt to the system's package manager: `apt`, `dnf`, `pacman` or `zypper` on Linux; `brew` on macOS; `winget`, `choco` or `scoop` on Windows. Prefer cross-platform managers when available: `pip`/`uv`, `cargo` and `npm`/`pnpm` work the same on Windows, macOS and Linux. To detect a tool, use `command -v <tool>` on Unix or WSL, and `Get-Command <tool>` or `where <tool>` on Windows. On Windows, running Claude Code via WSL makes the Unix commands in this manual valid.

> **Missing tool.** Follow the rule in [[TOOLING]] (status legend): a general-purpose command-line tool may be installed with a notice; a library, project dependency, model, extension, browser and service only with the user's permission; never fail silently.

> **Testing floor (applies above any section of this manual).** Write tests only for product logic. CI is the gate, once, after the push; without cloud CI, the selective pre-CI (T15) is the gate. No mutation testing, sabotage, audits, re-audits, twin-sweeps, reviewer question checklists, extra verification scripts or new local gates. Exception: security, privacy and irreversible deploy. A twin-sweep means hunting the same defect at other points after finding one. The T and A sections below are a catalog: they enter a project only when they test product logic, when they fall under the exception, or when the user asks. An audit of the exception runs once, without a re-audit; the fix for a finding is checked by the gate.

---

## Index

1. [Prerequisites and Installation](#1-prerequisites-and-installation)
2. [T1  -  Unit Tests](#t1--unit-tests)
3. [T2  -  Static Analysis](#t2--static-analysis)
4. [T3  -  Input Fuzzing](#t3--input-fuzzing)
5. [T4  -  Dynamic Memory Analysis](#t4--dynamic-memory-analysis)
6. [T5  -  Dependency Scanning](#t5--dependency-scanning)
7. [T6  -  API Testing](#t6--api-testing)
8. [T7  -  Binary Scanning](#t7--binary-scanning)
9. [T8  -  Secrets Verification](#t8--secrets-verification)
10. [T9  -  Network Testing](#t9--network-testing)
11. [T10  -  SQL Injection](#t10--sql-injection)
12. [T11  -  Network Protocol Fuzzing](#t11--network-protocol-fuzzing)
13. [T12  -  CVE Search in Dependencies](#t12--cve-search-in-dependencies)
14. [T14  -  Integration (Sandbox)](#t14--integration-sandbox)
15. [T15  -  Pre-CI · Mirror CI Locally](#t15--pre-ci--mirror-ci-locally) (tool installation in T15.0)
16. [A1  -  Discovery and Modeling](#a1--discovery-and-modeling)
17. [A2  -  Architecture and Layer Audit](#a2--architecture-and-layer-audit)
18. [A3  -  UI/UX and Accessibility](#a3--uiux-and-accessibility)
19. [A4  -  General C++ QA](#a4--general-c-qa)
20. [A5  -  Static and Dynamic C/C++ Analysis](#a5--static-and-dynamic-cc-analysis)
21. [A6  -  Test Coverage](#a6--test-coverage)
22. [A7  -  Dependencies and Coupling](#a7--dependencies-and-coupling)
23. [A8  -  .h vs .cpp Consistency](#a8--h-vs-cpp-consistency)
24. [A9  -  General Architectural Analysis](#a9--general-architectural-analysis)
25. [A10  -  Final Audit Report](#a10--final-audit-report)
26. [Problem Classification](#problem-classification)
27. [Patch Format](#patch-format)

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

## T15  -  Pre-CI · Mirror CI Locally

**Objective:** run only what the change touches. With cloud CI, CI becomes selective and local pre-CI is optional; without cloud CI, the selective pre-CI is the gate, once, before publishing. It works on any stack because the CI commands are exactly the same as the local commands.

**What runs:**

- what the change touches since the last published version: the tests linked to the files changed through the import graph, PLUS the tests that cite the path of a changed file in text;
- security and privacy, always;
- everything, when the tool, root configuration, dependency manifest or the selective runner itself changes.

In cloud CI, a new run cancels the old one on the same branch, never on a deploy; dependencies and ccache are cached, keyed by the lock file; a push with only docs skips the tests but still runs the secret scan and the privacy gate.

The full battery models in T15.1 to T15.4 are the complete battery of each stack, what runs when everything runs. Pre-CI stops at the first error and shows the time of each step (`set -e` and `time`). Rule of thumb: a check cannot cost more than the change it verifies; the time of each step shows where to cut. When a step fails, read the assertion before writing down the cause, and re-check a network failure twice before concluding.

### T15.0  Install required tools

Each stack requires a set of tools for the T15.X tests. Install them before first use; afterwards, only update when needed.

> **On Windows.** The cross-platform managers already cover Windows: `uv`/`pip` (Python), `cargo` (Rust) and `npm`/`pnpm` (Node) install the same way on Windows, macOS and Linux. Native equivalents when needed: Python, the `uv` installer (`powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`) or `pip`; Rust, `rustup-init.exe` or `winget install Rustlang.Rustup`; Node, `winget install OpenJS.NodeJS` or nvm-windows; system tools (cmake, clang, cppcheck), `winget`, `choco` or msys2. Alternative: running Claude Code via WSL makes the `apt` and `dnf` blocks of this T15.0 valid without translation.
If you run the mirror in a container, size RAM and the number of jobs (`-j`) by measuring the current machine, never by guessing; if the project needs another specification, ask the user.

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

**Container-level (any stack).** Privileged commands: follow the user's rules for elevation and show the transaction before running it.
```bash
# Fedora
sudo dnf install docker
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"  # log out and back in afterwards
# Debian/Ubuntu
sudo apt install docker.io
```

**Two levels of mirroring:**

1. **Host-level (fast; the default for tests without a window, including Qt widget tests with `QT_QPA_PLATFORM=offscreen`).** Run binary by binary on the host. Identical to CI except for the underlying OS (system libraries). Covers 90% of CI failures: lint, type-check, tests, contracts, security scan, build.
2. **Container-level (slow, identical; required for what needs a real window, which is isolated).** Run the Docker image that CI uses via `act` (GitHub Actions) or `docker run` directly. Also needed when OS-level dependencies are suspected (e.g., PySide6 + libGL).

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

Replicate in a container (1:1 with the GitHub Actions CI):

```bash
docker run --rm -v "$PWD":/work:Z -w /work -e QT_QPA_PLATFORM=offscreen \
  catthehacker/ubuntu:act-22.04 bash -c '
  apt-get update -qq && apt-get install -y -qq libxcb-cursor0 libxcb-icccm4 \
    libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
    libxcb-shape0 libxcb-sync1 libxcb-xfixes0 libxcb-xinerama0 libxcb-xkb1 \
    libxkbcommon-x11-0 libegl1 libgl1 libfontconfig1 libdbus-1-3 >/dev/null
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
  export PATH="$HOME/.local/bin:$PATH"
  uv sync --extra dev
  bash scripts/preci.sh
'
```

> On Fedora/SELinux the `:Z` flag is required on the mount. On Ubuntu/Debian `:rw` is enough.

### T15.2  C++ / Qt (CMake + Ninja)

In C++, the selective run executes ctest only for the targets that depend on the changed files, through the CMake graph, and runs everything when CMakeLists, toolchain or preset changes. Full battery, in `scripts/preci.sh`:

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

### Limitation

Container-level is only 100% identical if the CI image is public and pinned by digest. latest images may diverge between runs. For full reproducibility, pin the digest in CI (`image: catthehacker/ubuntu:act-22.04@sha256:...`) and use the same digest locally.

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
