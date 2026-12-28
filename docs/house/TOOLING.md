<!--
  docs/house sync
  origem: vault claudebrain / TOOLING.md
  sync_date: 2026-12-28
  hmac_vault_sha256: 2921bd8f193fce90bde52a5f135895882ffba07b4e967d74c211ab49e9313547
  transformacoes: T1=0 T2=0 T3a=0 T3=0 T4=0 T5=0 T6=4 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# TOOLING.md — Automatable FOSS Tools for the Agents

> 6th canonical manual of the vault. Catalog of the best free (FOSS) Linux tools, automatable via CLI/headless, mapped to the agents that must ALWAYS use them when the task calls for it. Status audited on the system (Fedora 44) on 2026-05-28; that of the vulnerability checkers in section 4, on 2026-12-28 (Fedora 45).

Hub: [[Standards]]. Siblings: [[CONTRACT]], [[TESTES]], [[AGILE]], [[DEPLOY_CHECKLIST]], [[AUDITORIAS]]. Organization: [[ORG]].

## Status legend

- ✓ **have** (installed on the system)
- ⬇ **download** (missing; install per the rule below)
- ↺ **prefer** (we have the modern one; use it instead of the legacy one)

Rule: the agent always uses the canonical tool for its domain whenever applicable (it does not reinvent things in raw shell). If one is missing (⬇), a general-purpose command-line tool may be installed with the command in this table, with a warning. Libraries, project dependencies, models, extensions, browsers and services only with the user's permission. If something is missing without permission, stop and say what is missing; do not proceed by workaround; never fail silently. Respect hardware limits (feedback_hardware_resource_limits) and MCP priority (feedback_mcp_priority). Heavy work (build, type checking, test suite, test browser) follows these rules:

- Send every heavy job through the queue, one at a time and in order of arrival, with `pesado --teto <minutes> -- <command>` (the queue is called by its bare name, from the PATH).
- Run light work (under 1 minute and under 1 GB of memory: self-test, lint, a single-file test) outside the queue, with `taskset -c 2-15` and `nice -n 19`: it is not a heavy job, and waiting in the queue would cost more than the work itself.
- Give each job a 15-minute cap (`--teto`, the default), adjustable in the project's canon, because a stuck job must not hold up the queue.
- Split the long suite into parts, because each part fits within the cap.
- Add no `taskset`, `systemd-run` or `nice` around or inside the queued command: the queue already keeps cores 0 and 1 free and runs each job under `nice -n 19`, in a scope with `TasksMax=400` and `MemoryMax=6G`. Raise the memory cap with `--mem` in the project when needed, because a large C++ link may need more.
- Let publication jump the queue: it runs directly, outside it.
- Always take the queue and the locks in the same order, the queue outside and the test-server port lock inside, because a swapped order leaves two agents waiting on each other.
- Before browser testing, check that the port is free.

Use without waste:

- a process stops by pid, never by text pattern;
- wait for the end notification, without short polling;
- cheap worktree: `git worktree add --no-checkout`, with the dependencies linked by symlink, without reinstalling per part; in C++, a single `ccache` folder shared by all worktrees and the build outside the tree;
- for logs with private data, `grep` only the test name and the assertion.

> **Command portability (OS-agnostic).** The install commands use `dnf` (Fedora/RHEL) and `apt` (Debian/Ubuntu) as examples. Adapt to the system's package manager: `apt`, `dnf`, `pacman` or `zypper` on Linux; `brew` on macOS; `winget`, `choco` or `scoop` on Windows. Prefer cross-platform package managers where available: `pip`/`uv`, `cargo` and `npm`/`pnpm` work the same on Windows, macOS and Linux. To detect a tool, use `command -v <tool>` on Unix or WSL, and `Get-Command <tool>` or `where <tool>` on Windows. On Windows, running Claude Code via WSL makes the Unix commands in this manual valid.

---

## 1. Base (all agents)

| Tool | Status | Purpose | Install |
|---|---|---|---|
| ripgrep (`rg`) | ✓ | fast code search (prefer over grep) | `sudo dnf install ripgrep` |
| fd (`fd`) | ✓ | file search (prefer over find) | `sudo dnf install fd-find` |
| fzf | ✓ | interactive fuzzy selection | `sudo dnf install fzf` |
| jq | ✓ | manipulate JSON | `sudo dnf install jq` |
| yq (mikefarah) | ⬇ | manipulate YAML | `go install github.com/mikefarah/yq/v4@latest` |
| git-delta (`delta`) | ⬇↺ | readable diff (prefer over raw diff) | `sudo dnf install git-delta` |
| GNU parallel | ⬇ | parallelize jobs in shell | `sudo dnf install parallel` |
| entr | ⬇ | run a command when a file changes | `sudo dnf install entr` |

---

## 2. Code engineering (software-architect, tech-lead, backend, frontend, mobile)

| Tool | Status | Purpose | Agents | Install |
|---|---|---|---|---|
| ast-grep (`sg`) | ✓ | AST-based search/refactor | architect, tech-lead, backend, frontend | `cargo install ast-grep` |
| tokei | ⬇ | count LoC per language (prefer over cloc) | architect, tech-lead, internal-auditor | `sudo dnf install tokei` |
| cmake / ninja / make | ✓ | C++/Qt build | backend, architect | `sudo dnf install cmake ninja-build make` |
| ccache | ⬇ | compile cache for C/C++ | backend | `sudo dnf install ccache` |
| mold | ⬇ | fast linker, where the project allows it | backend | `sudo dnf install mold` |
| pre-commit | ⬇ | lint/format hooks at commit | tech-lead, all engineers | `pipx install pre-commit` |
| ruff | ⬇ | Python lint+format (replaces flake8+black+isort) | backend, data | `uv tool install ruff` |
| shellcheck | ⬇ | shell lint | all engineers, devops | `sudo dnf install ShellCheck` |
| shfmt | ⬇ | shell format | devops | `go install mvdan.cc/sh/v3/cmd/shfmt@latest` |
| biome | ⬇ | JS/TS lint+format (replaces eslint+prettier) | frontend | `npm i -g @biomejs/biome` |
| clang-format / clang-tidy | ✓ | C++ format+lint | backend, architect | `sudo dnf install clang-tools-extra` |
| cppcheck | ✓ | static analysis C/C++ | backend, tech-lead | `sudo dnf install cppcheck` |
| yamllint | ⬇ | YAML lint | devops | `pipx install yamllint` |
| hadolint | ⬇ | Dockerfile lint | devops | binary at github.com/hadolint/hadolint/releases |
| taplo | ⬇ | TOML lint/format | backend | `cargo install taplo-cli` |

---

## 3. QA and Performance (qa-engineer, performance-engineer)

| Tool | Status | Purpose | Agents | Install |
|---|---|---|---|---|
| pytest | ⬇ | Python tests (per venv) | qa, data | `uv pip install pytest` (in the venv; library: only with the user's permission) |
| ctest | ✓ | C++/CMake tests | qa, backend | (ships with cmake) |
| playwright | ✓ | e2e browser | qa, frontend | uses an installed browser; downloading browser engines only with the user's permission. Package: `npm i -g playwright` |
| k6 | ⬇ | scriptable HTTP load test | performance, qa | binary at dl.k6.io |
| locust | ⬇ | Python load test | performance | `pipx install locust` |
| hyperfine | ⬇ | reproducible CLI benchmark | performance, qa | `sudo dnf install hyperfine` |
| perf | ✓ | CPU profiling (kernel) - **(Linux; on mac use Instruments/`sample`, on Windows use WPR/ETW or WSL)** | performance | `sudo dnf install perf` |
| valgrind | ✓ | memcheck/callgrind - **(Linux/macOS; on Windows use Dr. Memory or WSL)** | performance, backend | `sudo dnf install valgrind` |
| heaptrack | ✓ | heap profiling - **(Linux; on mac and Windows use the native profiler or WSL/container)** | performance | `sudo dnf install heaptrack` |
| py-spy | ⬇ | Python sampling profiler | performance, data | `pipx install py-spy` |
| strace / ltrace | ✓/⬇ | syscall/libcall tracing - **(Linux; on mac use `dtruss`/Instruments, on Windows use WSL or Process Monitor)** | performance, linux-diag | `sudo dnf install strace ltrace` |

---

## 4. Security (security-engineer, network-security-engineer, internal-auditor, Narciso/CISO)

| Tool | Status | Purpose | Agents | Install |
|---|---|---|---|---|
| semgrep | ⬇ | multi-language SAST | security, internal-auditor | `pipx install semgrep` |
| gitleaks | ✓ | secret scan in git; a bare `gitleaks git` skips merge commits, so use the command in [[TESTES]], section T15 | security, internal-auditor | `sudo dnf install gitleaks` |
| trufflehog | ⬇ | secret scan (verified) | security | `go install github.com/trufflesecurity/trufflehog/v3@latest` |
| trivy | ✓ | container/IaC/deps scan | security, devops, auditor | aquasecurity repo (dnf) |
| grype | ✓ | image vulnerability scan | security, devops | anchore script |
| syft | ⬇ | generate SBOM | security, compliance-legal, auditor | anchore script |
| bandit | ⬇ | Python SAST | security, backend | `pipx install bandit` |
| osv-scanner | ✓ | CVE check of lock files in several languages at once, via OSV | security, devops | `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest` |
| pip-audit | ✓ | CVE check of Python dependencies: `pip-audit -r requirements.txt` | security, backend, devops | `pipx install pip-audit` |
| npm audit | ✓ | CVE check of Node dependencies, from the lock: `npm audit --package-lock-only --audit-level=high` | security, frontend, devops | (ships with npm) |
| composer audit | ✓ | CVE check of PHP dependencies, from the lock: `composer audit --locked` | security, backend, devops | (ships with Composer: `sudo dnf install composer`) |
| govulncheck | ⬇ | CVE check of Go code and the standard library: `govulncheck ./...`; fails only for a flaw in a function the code calls | security, backend, devops | `go install golang.org/x/vuln/cmd/govulncheck@latest` (again after each new Go version) |
| OSV API | ✓ | CVE check of C/C++ libraries that CMake pins by git commit, which pip-audit, grype and trivy do not read: one query per commit to `https://api.osv.dev/v1/query` | security, backend, devops | (no install: `curl` and `jq`) |
| nuclei | ✓ | template-based DAST scan | security, network-security | `go install github.com/projectdiscovery/nuclei/v3@latest` |
| OWASP ZAP | ⬇ | web DAST (headless) | security | flatpak `org.zaproxy.ZAP` |
| nmap | ✓ | port/service scan (authorized) | network-security, network | `sudo dnf install nmap` |
| openssl | ✓ | crypto, cert/TLS inspection | security, network-security | (base) |
| cosign | ⬇ | sign/verify artifact | security, devops | `go install github.com/sigstore/cosign/v2/cmd/cosign@latest` |
| age + sops | ⬇ | secret encryption / secrets in git | security, devops | `sudo dnf install age` ; sops binary |
| lynis | ✓ | host hardening audit - **(Linux/macOS; on Windows use WSL or a native baseline tool)** | internal-auditor, network-security | `sudo dnf install lynis` |
| chkrootkit | ✓ | rootkit detection - **(Linux; on mac and Windows use the platform's antimalware or WSL/container)** | network-security | `sudo dnf install chkrootkit` |
| OpenSCAP (`oscap`) | ⬇ | CIS compliance/benchmark - **(Linux; on mac and Windows use the platform's native SCAP or WSL/container)** | internal-auditor, security | `sudo dnf install openscap-scanner scap-security-guide` |

**In CI.** [[TESTES]], section T15, says when the secret scan and the CVE check run. The ready-made jobs are in `skills/proj_software/templates/ci/` of the bigtech plugin, and its `perfis.md` says which checker goes with each kind of project. An empty answer from OSV proves nothing by itself: in the same run, check something with a known flaw, and fail if it is not found.

---

## 5. Network (network-engineer)

| Tool | Status | Purpose | Install |
|---|---|---|---|
| dig / drill | ✓/⬇ | DNS lookup | `sudo dnf install bind-utils` |
| mtr | ⬇ | continuous traceroute | `sudo dnf install mtr` |
| iperf3 | ⬇ | measure bandwidth between hosts | `sudo dnf install iperf3` |
| tcpdump / tshark | ✓ | packet capture | `sudo dnf install tcpdump wireshark-cli` |
| nftables (`nft`) | ✓ | firewall (prefer over iptables) - **(Linux; on mac use `pf`/`pfctl`, on Windows use `netsh advfirewall` or `New-NetFirewallRule`)** | (base) |
| wireguard-tools (`wg`) | ⬇ | modern VPN | `sudo dnf install wireguard-tools` |
| ss | ✓ | sockets/connections | (base) |
| ipcalc | ✓ | subnet calculation | `sudo dnf install ipcalc` |
| whois | ⬇ | registry lookup | `sudo dnf install whois` |
| bandwhich / nethogs | ⬇ | bandwidth use per process | `cargo install bandwhich` / `sudo dnf install nethogs` |
| dog | ⬇ | modern DNS client | `cargo install dog` |

---

## 6. DevOps / Infra (devops-sre)

| Tool | Status | Purpose | Install |
|---|---|---|---|
| docker / podman | ✓ | containers | `sudo dnf install podman` |
| OpenTofu (`tofu`) | ⬇ | IaC (replaces Terraform, FOSS) | get.opentofu.org script |
| ansible | ⬇ | config automation | `sudo dnf install ansible` |
| kubectl / k9s / helm | ⬇ | Kubernetes (only if there is k8s) | k8s repo / binaries |
| just | ⬇ | task runner (replaces task makefile) | `sudo dnf install just` |
| restic / borg | ⬇ | backup with dedup+encryption | `sudo dnf install restic borgbackup` |
| caddy | ⬇ | reverse proxy + automatic TLS | `sudo dnf install caddy` |
| prometheus / loki / vector | ⬇ | metrics/logs/telemetry pipeline | upstream binaries |
| direnv | ⬇ | per-directory env | `sudo dnf install direnv` |

---

## 7. Data (data-engineer, data-scientist, ml-engineer, Cândido/CDO)

| Tool | Status | Purpose | Install |
|---|---|---|---|
| duckdb | ⬇ | local file-based OLAP (CSV/Parquet/JSON) | binary at duckdb.org |
| sqlite3 | ✓ | embedded DB / analysis | `sudo dnf install sqlite` |
| miller (`mlr`) | ⬇ | process CSV/TSV/JSON in a pipe | `sudo dnf install miller` |
| dasel | ⬇ | unified query for JSON/YAML/TOML/CSV | `go install github.com/TomWright/dasel/v2/cmd/dasel@latest` |
| dbt | ⬇ | analytics transformation (ELT) | `pipx install dbt-core` |
| ollama | ✓ | local LLM (measure your machine's VRAM and RAM before choosing the model) | (installed) |
| whisper.cpp | ⬇ | local STT | build from github.com/ggerganov/whisper.cpp |

---

## 8. Docs and Diagrams (technical-writer, everyone who produces docs, C-levels)

| Tool | Status | Purpose | Install |
|---|---|---|---|
| pandoc | ⬇ | universal document conversion | `sudo dnf install pandoc` |
| mermaid-cli (`mmdc`) | ⬇ | render Mermaid -> SVG/PNG | `npm i -g @mermaid-js/mermaid-cli` |
| graphviz (`dot`) | ✓ | graph-based diagram | `sudo dnf install graphviz` |
| d2 | ⬇ | modern diagram-as-code | get.d2lang.com script |
| plantuml | ⬇ | UML/sequence | `sudo dnf install plantuml` |
| mkdocs-material | ⬇ | docs site | `pipx install mkdocs-material` |
| hugo | ⬇ | static site/blog (content-seo) | `sudo dnf install hugo` |
| asciidoctor | ⬇ | technical AsciiDoc docs | `sudo dnf install asciidoctor` |
| typst | ⬇ | modern typography/PDF (LaTeX alternative) | `cargo install typst-cli` |
| vale | ⬇ | prose/style lint | binary github.com/errata-ai/vale |
| lychee | ⬇ | check broken links | `cargo install lychee` |

---

## 9. Accessibility and Web Perf (accessibility-specialist, frontend, content-seo)

| Tool | Status | Purpose | Install |
|---|---|---|---|
| pa11y | ⬇ | automated a11y audit | `npm i -g pa11y` |
| axe-core CLI | ⬇ | WCAG a11y | `npm i -g @axe-core/cli` |
| lighthouse | ⬇ | Core Web Vitals, perf, SEO, a11y | `npm i -g lighthouse` |
| lhci | ⬇ | Lighthouse CI with budget | `npm i -g @lhci/cli` |
| imagemagick (`convert`/`magick`) | ✓ | process images | `sudo dnf install ImageMagick` |
| ffmpeg | ✓ | process audio/video | `sudo dnf install ffmpeg` |
| oxipng / jpegoptim | ⬇ | optimize web images | `cargo install oxipng` / `sudo dnf install jpegoptim` |

---

## 10. Business: License, Finance, Advanced VCS

| Tool | Status | Purpose | Agents | Install |
|---|---|---|---|---|
| scancode-toolkit | ⬇ | OSS license scan | compliance-legal, Cláudio/CLO, auditor | `pipx install scancode-toolkit` |
| reuse | ⬇ | license compliance (SPDX) | compliance-legal | `pipx install reuse` |
| syft | ⬇ | SBOM (also licenses) | compliance-legal, security | anchore script |
| hledger | ⬇ | plain-text accounting | Confúcio/CFO | `sudo dnf install hledger` |
| gh | ✓ | GitHub CLI | all | `sudo dnf install gh` |
| jujutsu (`jj`) | ⬇ | modern VCS on top of git | tech-lead (optional) | `cargo install jujutsu` |

---

## 11. Canonical kit per agent (ALWAYS use when the task calls for it)

| Agent | Canonical tools |
|---|---|
| software-architect | dot, d2, plantuml, mermaid-cli, ast-grep, tokei |
| tech-lead | ast-grep, tokei, cppcheck, semgrep, pre-commit, delta |
| backend-engineer | toolchain, ruff/bandit, shellcheck, duckdb/sqlite, jq/yq, httpie, semgrep |
| frontend-engineer | biome, playwright, lighthouse, pa11y, axe |
| mobile-engineer | native toolchain, lighthouse (web views), adb |
| devops-sre | podman, tofu, ansible, just, restic, caddy, hadolint, yamllint, age/sops, trivy |
| network-engineer | dig, mtr, iperf3, tcpdump/tshark, wg, nmap, ss, ipcalc, whois |
| network-security-engineer | nft, nmap, suricata, fail2ban, tcpdump/tshark, openssl, lynis, nuclei (nft, fail2ban and lynis are Linux; on mac and Windows use the native equivalent or WSL/container) |
| qa-engineer | pytest, ctest, playwright, hyperfine, k6 |
| performance-engineer | k6, locust, hyperfine, perf, valgrind, heaptrack, py-spy, strace |
| security-engineer | semgrep, gitleaks, trufflehog, trivy, grype, syft, bandit, osv-scanner, nuclei, zaproxy, cosign, openssl |
| data-engineer | duckdb, sqlite, miller, dasel, jq/yq, dbt |
| data-scientist | python (pandas/sklearn), duckdb, py-spy |
| ml-engineer | ollama, whisper.cpp, python ML |
| accessibility-specialist | pa11y, axe, lighthouse |
| technical-writer | pandoc, mermaid-cli, d2, plantuml, vale, lychee, mkdocs |
| content-seo | lighthouse, lychee, wget, hugo, pa11y |
| internal-auditor | lynis, oscap, trivy, semgrep, gitleaks, syft, tokei, scancode |
| compliance-legal | scancode-toolkit, reuse, syft, licensee |
| linux-diag | strace, ss, dig, tcpdump, lynis (read-only, NEVER modifies) |

---

## 12. Status summary

- **We already have (✓):** git, gh, rg, fd, fzf, jq, ast-grep, cmake, ninja, make, gcc/clang, clang-format/tidy, cppcheck, ctest, playwright, gitleaks, trivy, grype, osv-scanner, pip-audit, nuclei, nmap, openssl, lynis, chkrootkit, sqlite3, graphviz, perf, valgrind, heaptrack, strace, ffmpeg, imagemagick, ollama, python3/pipx/uv, wget, tcpdump, tshark, dig, nft, httpie, ss, arp-scan, ipcalc, docker, podman, npm, composer, cargo, go.
- **Prefer (↺):** rg over grep, fd over find, delta over diff, nft over iptables, uv/pipx over global pip, biome over eslint+prettier, ruff over flake8+black, tokei over cloc, tofu over terraform.
- **Download (⬇):** on demand, command on each tool's line. Suggested tier 1 (most used): ruff, shellcheck, shfmt, yamllint, vale, semgrep, syft, pandoc, mermaid-cli, duckdb, yq, miller, hyperfine, delta, pa11y, lighthouse, restic, parallel, entr, tokei.

---

## Links

- [[Standards]] · [[ORG]] · [[CONTRACT]] · [[TESTES]] · [[AGILE]] · [[DEPLOY_CHECKLIST]] · [[AUDITORIAS]]
- CLAUDE · TODO · [[pipeline_release_1.0]]
