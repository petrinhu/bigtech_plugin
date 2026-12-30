# bigtech

[![Version](https://img.shields.io/github/v/tag/petrinhu/bigtech_plugin?sort=semver&label=version)](CHANGELOG.md)
[![CI](https://img.shields.io/github/actions/workflow/status/petrinhu/bigtech_plugin/ci.yml?branch=main&label=CI)](https://github.com/petrinhu/bigtech_plugin/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/petrinhu/bigtech_plugin)](LICENSE)
[![Agents](https://img.shields.io/badge/agents-71-yellow)](#agents)
[![Skills](https://img.shields.io/badge/skills-16-yellow)](#skills)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](#python-311-or-newer)
[![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)](#compatibility)
[![Language](https://img.shields.io/badge/lang-pt--br%20%2F%20en-lightgrey)](#english)

**[English](#english)** (below) · **[Português](#português)** (abaixo)

---

## English

> Structure any project like a digital-product company: a constellation of 71 agents (12 C-level + 59 operational), 16 skills, and governance and TDD hooks. Scales from **early** through **scale** to **bigtech** (deprecated alias: `solo` → `early`).

### Welcome, supreme leader

You, who install and operate this plugin, are the **supreme leader of this organization: the CEO of your bigtech.** The C-level constellation (Celso/CEO included) proposes and executes, but **the final word is always yours.**

High-stakes decisions (macro architecture, scope, stack, go/no-go, irreversible deploys, spend, any hard-to-reverse choice) are yours. When in doubt, or when more than one viable option exists, the agents do not decide on their own: they ask (the recommended option comes first). The team works for you.

### What it is

`bigtech` packages a complete product-and-engineering organization as a plugin for Claude Code:

- **71 agents.** 12 C-level (strategy, product, engineering, marketing, operations, security, data, AI, finance, revenue, legal, chief of staff) and 59 operational agents that do the work, including the game-development squad and the medical-expert agents.
- **16 skills.** Orchestration skills (`/bigtech:bigtech`, `/bigtech:proj_software`, `/bigtech:proj_jogo`, `/bigtech:tab_pendencias`), agent shortcuts (`/bigtech:dr-advogado`, `/bigtech:dr-medico-perito`, `/bigtech:dr-medico-psiquiatra`, `/bigtech:dr-medico-trabalho`, `/bigtech:learning-designer`, `/bigtech:suporte-linux`, `/bigtech:visual-design-director`), the case orchestrator `/bigtech:pericia-medica`, and four operational skills: `/bigtech:watchcode`, `/bigtech:manter_ligado`, `/bigtech:eficacia` and `/bigtech:autopilot`. `github-gossips` left the plugin and stays available outside it.
- **Governance and TDD hooks.** Test guard-rail (red, green, refactor), a reminder to classify the project size, operating-mode reinforcement, bootstrap of the manuals into the session, and the `eficacia` skill's "leader asleep" lock, which queues questions and permission requests instead of leaving a session waiting for you.

The core principle: **the process adapts to the size of the project, never the other way around.** A 200-line CLI does not summon the whole team. The Chief of Staff classifies the size and turns on only what is needed, preventing over-engineering.

**Canonical project sizes (values of --porte):** `early` | `scale` | `bigtech`. Headcount is an auxiliary note, not a size value. Legacy `--porte solo` and marker `porte=solo` normalize to `early` (floor is always at least early).

### Installation

Install on **Claude Code** (native plugin). Each step below is a command you run in your terminal.

#### Claude Code (native plugin)

**Prerequisite:** `python3` 3.11 or newer on your PATH (`python3 --version`). Hooks spawn as `python3`.

- **Linux:** usually present; else `sudo apt install python3` (or `dnf` / `pacman` / `zypper`).
- **macOS:** `brew install python` or the installer from [python.org](https://www.python.org/downloads/); the `python3` of the Xcode Command Line Tools is still 3.9, too old.
- **Windows (native):** Microsoft Store Python registers the `python3` alias (recommended). The python.org installer may only provide `python`/`py`; in that case, download [`python3.cmd`](bin/python3.cmd) into a folder of your PATH (it forwards `python3` to `py`), or use **WSL**.

#### Python 3.11 or newer

Check in the regular terminal (not inside Claude Code):

```bash
python3 --version
```

If it prints `Python 3.11` or newer, such as `Python 3.12.3`, you are done; go to [Recommended dependencies](#recommended-dependencies). If it prints an older version, as on Ubuntu 22.04 (3.10) or Debian 11 (3.9), install 3.11 alongside the system Python: on Ubuntu 22.04, through the deadsnakes PPA or uv; on Debian 11, through uv or pyenv.

Do not replace the system `/usr/bin/python3` (for example, with `update-alternatives`): Ubuntu's and Debian's own tools depend on the default Python. The routes below change `python3` for your user only.

##### Ubuntu 22.04 with the deadsnakes PPA

```bash
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.11
```

The PPA installs the `python3.11` command and leaves `python3` alone, still at 3.10. For the hooks to find 3.11 under the name `python3`, create a link in your user's program folder (this step is not on the PPA page):

```bash
mkdir -p ~/.local/bin
ln -s /usr/bin/python3.11 ~/.local/bin/python3
```

Ubuntu's default `~/.profile` puts `~/.local/bin` at the front of the PATH when you log in, if the folder already exists. If you just created it, log out of Ubuntu and log back in.

##### Ubuntu 22.04 or Debian 11 with uv

uv downloads an already built Python, without `sudo`. Install uv:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Without `curl`, use `wget -qO- https://astral.sh/uv/install.sh | sh`. Then open a new terminal and install 3.11:

```bash
uv python install 3.11 --default
```

`--default` puts the `python3` and `python` commands in `~/.local/bin`, in addition to `python3.11`; without it, you only get `python3.11`. The uv documentation marks this option as experimental, and uv may show a warning about it. If `~/.local/bin` is not on your PATH, run `uv python update-shell` and open another terminal.

##### Debian 11 with pyenv

pyenv builds Python from source. First, install the build dependencies (the list already includes `curl` and `git`, which the pyenv installer uses):

```bash
sudo apt update; sudo apt install make build-essential libssl-dev zlib1g-dev \
libbz2-dev libreadline-dev libsqlite3-dev curl git \
libncursesw5-dev xz-utils tk-dev libxml2-dev libxmlsec1-dev libffi-dev liblzma-dev libzstd-dev
```

Install pyenv, set up your shell and restart it:

```bash
curl -fsSL https://pyenv.run | bash
~/.pyenv/bin/pyenv init --install
exec "$SHELL"
```

Install 3.11 and make it your user's default:

```bash
pyenv install 3.11
pyenv global 3.11
```

##### Final check

Open a new terminal and run `python3 --version` again: it should print something like `Python 3.11.18`. If Claude Code was open, close it and start it again from that terminal, so the hooks use the new `python3`.

##### Sources

Commands checked against the official pages on 2026-12-03.

- [deadsnakes PPA on Launchpad](https://launchpad.net/~deadsnakes/+archive/ubuntu/ppa)
- [Ubuntu 22.04 default `~/.profile`](https://git.launchpad.net/ubuntu/+source/bash/plain/debian/skel.profile?h=ubuntu/jammy)
- uv: [installation](https://docs.astral.sh/uv/getting-started/installation/), [installing Python](https://docs.astral.sh/uv/guides/install-python/) and [`python3` and `python` executables](https://docs.astral.sh/uv/concepts/python-versions/#installing-python-executables)
- pyenv: [installation and shell setup](https://github.com/pyenv/pyenv#installation), [version prefix](https://github.com/pyenv/pyenv#prefix-auto-resolution-to-the-latest-version) and [build dependencies](https://github.com/pyenv/pyenv/wiki#suggested-build-environment)

#### Recommended dependencies

**The recommended dependencies are not required:** bigtech works without them, but with fewer features. To get them all, install the full bundle, `bigtech-completo`, which brings everything at once. If you decline the dependencies, know what stops working:

- **Without `superpowers`:** `/bigtech:proj_software` and `visual-design-director`, when they run in the main conversation (not inside an agent), lose the brainstorming (a conversation to settle an unclear request), the written plan, and the test-first cycle (TDD). Engineering agents keep working, just without that reference.
- **Without `playwright`:** the session cannot control a browser (open a page, click, take a screenshot). `accessibility-specialist` loses browser checks. With it, the `@playwright/mcp` package is downloaded from the internet every time its server starts; without network access, there is no browser.
- **Without `frontend-design`:** interface design uses only the principles already built into the frontend and visual design agents. You lose the newer, canonical version of the skill. The impact is small.

**How to install.** First add the marketplaces (the catalogs where plugins come from), then install the bundle. If a marketplace is already added, skip its line:

```
claude plugin marketplace add anthropics/claude-plugins-official
claude plugin marketplace add https://github.com/petrinhu/bigtech_plugin
claude plugin install bigtech-completo@petrinhu
```

**To decline the dependencies**, install only the core, after the second line above. No dependency comes with it:

```
claude plugin install bigtech@petrinhu
```

**Limits you should know:**

- If the full bundle is installed without the marketplaces above, it stays installed but does not load. bigtech warns about this at the start of each session.
- To decline ONE recommended plugin after installing the full bundle, you must uninstall the bundle: `claude plugin uninstall bigtech-completo@petrinhu`. The dependencies stay active after that.
- `claude plugin prune` removes the leftover dependencies, but it also removes `bigtech`, which then has to be installed again.

**After install:** restart the Claude Code session, so that the start-of-session hook can load the manuals. To check, `claude plugin list` must show `bigtech@petrinhu` as enabled.

**Name conflicts (check before installing).** If global agents, skills, or hooks in `~/.claude/` already use the same names as this plugin, do **not** install over them. Prefer an isolated profile (`CLAUDE_CONFIG_DIR=...`) or retire only the global copies whose names this plugin ships (listed under Agents and Skills below). Since 2.0.0 that list includes the `dr-*` agents and the game-development squad, so global copies of them collide too. Do **not** delete personal agents whose names are not in this plugin. Detail: [LLM.md](LLM.md) and the [Installation wiki page](https://github.com/petrinhu/bigtech_plugin/wiki/Instalacao).

If you are an AI agent installing on behalf of a user, follow [LLM.md](LLM.md).

#### Install from inside a session

You can also install without leaving Claude Code. Type these lines **inside** a Claude Code session, not at the terminal prompt (`/plugin` runs only in an interactive terminal session). If a marketplace is already added, skip its line:

```
/plugin marketplace add anthropics/claude-plugins-official
/plugin marketplace add https://github.com/petrinhu/bigtech_plugin
/plugin install bigtech-completo@petrinhu
```

For the core only, use `bigtech@petrinhu`. On Claude Code 2.1.339 or newer, the last line installs right away, for you, in every project. On older versions, it opens the `/plugin` panel on the plugin's details: choose **Install for you (user scope)**. To review the plugin before installing, run `/plugin` alone: the panel opens on the **Discover** tab. Then restart the session, as in **After install** above.

#### Updating from 2.x to 3.0.0

The steps are the same from any 2.x version. Run in your terminal:

```
claude plugin marketplace update petrinhu
claude plugin update bigtech@petrinhu
claude plugin update bigtech-completo@petrinhu
```

The first line refreshes the catalog. The second updates the core, which you have with either install. Run the third only if you installed the full bundle. Then run `/reload-plugins` in each session that is already open, or restart it; new sessions start with the new version. After that:

- **Where the `watchcode` watch was on,** run `/bigtech:watchcode --on` again. Since 2.9.0, `/clear` ends the watch.
- **If you use the `eficacia` timer,** run `vigia.sh instalar` again (see **Optional: eficacia** below).
- **If you come from before 2.3.14,** check that you have Python 3.11 or newer. If you copied the `tab_pendencias` freshness hook into a project ([recipe](skills/tab_pendencias/tools/README.md#per-project-recommended)), copy its files again: there are five now.

The wiki section [Updating from 2.x to 3.0.0](https://github.com/petrinhu/bigtech_plugin/wiki/Instalacao#updating-from-2x-to-300) says what behaves differently, which agents may lose the session's task list, how to go back to an earlier version, and how to turn on automatic updates.

#### What runs by itself, and how to turn it off

In every session, Claude reads the names and descriptions of the agents and skills, and the hooks run on your computer. `claude plugin details bigtech@petrinhu` shows, in the `Always-on` line, how many tokens (pieces of text, the unit of your usage) that adds. The tools that watch your machine or work on their own start only when you turn them on.

To turn the plugin off, run `claude plugin disable bigtech@petrinhu`; if you installed the full bundle, disable `bigtech-completo@petrinhu` first. The wiki table [What runs by itself](https://github.com/petrinhu/bigtech_plugin/wiki/Instalacao#what-runs-by-itself-what-it-costs-and-how-to-turn-it-off) lists each part, what it costs, how to turn it off, and how to uninstall.

#### Optional: manter_ligado (Linux with systemd only)

`manter_ligado` keeps the data connection alive with the lid closed and saves the state of the sessions at 5% battery, without shutting the machine down. It depends on systemd and runs only on Linux with systemd.

#### Optional: eficacia (Linux with systemd only)

The `eficacia` timer checks the sessions every 5 minutes without using an AI model. It needs Linux with `systemd --user`. To turn it on, run in your terminal:

```
bash ~/.claude/plugins/cache/petrinhu/bigtech/<version>/skills/eficacia/bin/vigia.sh instalar --intervalo 5
```

Replace `<version>` with the version that `claude plugin list` shows for `bigtech@petrinhu`; `claude plugin list --json` gives the whole folder in the `installPath` field. Or ask a session for `/bigtech:eficacia --gerente`, which checks the timer and offers to install it.

Without the timer, the watch that alerts you when a session stalls is off. The "leader asleep" lock and the queue keep working, because they follow the autopilot: `/autopilot --sleep`, typed by you in a session, turns the lock on for that session's project (its git repository or, outside git, the folder where you typed it) for up to 10 hours, and `/autopilot --wake` delivers that project's items from the queue. After each plugin update, run `instalar` again from the new version's folder; to turn the timer off, run `remover` in its place.

### Usage

The user's instructions (the global CLAUDE.md and the project CLAUDE.md, and the rules they reference) take precedence over this plugin's manuals, agents, and reminders in any conflict. Where they diverge, follow the user's instructions.

The 4 orchestration skills are the entry points: `/bigtech:bigtech`, `/bigtech:proj_software`, `/bigtech:proj_jogo` and `/bigtech:tab_pendencias`. Invoke them with a slash or describe your intent in natural language: Claude picks the skill whose description matches the request, and, in a project not yet classified, the mode reinforcement points requests for the constellation to `/bigtech:bigtech`. The other skills are agent shortcuts, a case orchestrator, or operational tools, listed under [Skills](#skills).

Always type the `bigtech:` prefix. With it, the command reaches the plugin's skill even when another skill has the same name; the name without the prefix only works while no other skill or command uses it.

#### `/bigtech:bigtech`: assemble the constellation

Business and leadership layer (product, marketing, sales, legal, finance, release). Invokes the Chief of Staff (Cósimo), who classifies the size, recommends the pipeline variant (the user confirms), and returns the activation map: which C-levels and operational agents to turn on, and in which of the 12 phases.

```
/bigtech:bigtech ./my-project
/bigtech:bigtech "scheduling app for clinics" --porte early --dispatch
```

Use it when you want to "assemble the team", "organize it like a bigtech", "which pipeline and which agents", "who leads this", or "classify the size".

#### `/bigtech:proj_software`: SDLC engine

Orchestrates the software development life cycle across 5 macro-phases, allocating the engineering agents by level, with an anti-over-engineering gatekeeper and cross-cutting security (shift-left). This is where `/bigtech:bigtech` delegates engineering execution.

```
/bigtech:proj_software
/bigtech:proj_software "payments API with idempotency"
```

Use it when starting a new software project: "I'm going to build software", "new system", "build a feature", "which flow to follow".

#### `/bigtech:proj_jogo`: game-development engine

The game counterpart of `/bigtech:proj_software`: runs the game-development life cycle across 5 macro-phases with the game squad, with an anti-over-engineering gatekeeper sized from game jam to AAA.

```
/bigtech:proj_jogo
/bigtech:proj_jogo "2D platformer for a 48-hour game jam"
```

Use it when the project is a game: "I'm going to make a game", "new game", "game design", "game jam".

#### `/bigtech:tab_pendencias`: WSJF planning table

Creates and maintains a backlog table ordered top to bottom in the sequence that minimizes rework, combining topological ordering (dependency) with WSJF (value). The "Wave" column marks steps of equal value that run in parallel.

```
/bigtech:tab_pendencias --create
/bigtech:tab_pendencias --show
/bigtech:tab_pendencias --reorder
```

Use it to plan steps, order the backlog, or ask "what's left" and "in what order to do it".

**Keeping the table fresh.** Marking a status is cheap and manual; reordering is expensive and rare. When you commit work that closes or advances a `TODO.md` item, cite the item ID in the commit message and touch the `Status` column in the same commit (delivered implementation → `🔍 Pendente verificação`; `✅` once the branch CI is green). Reordering, by contrast, runs only through `--reorder`, and only when a prioritization input changes and you decide to reorder. See [docs/tabela-pendencias-frescor.md](docs/tabela-pendencias-frescor.md).

### Skills

Each skill is invoked with the plugin prefix, as `/bigtech:<skill>`.

| Skill | Kind | Function |
|---|---|---|
| `bigtech` | orchestration | Assembles the constellation and classifies the project size. |
| `proj_software` | orchestration | Runs the software life cycle (SDLC) in 5 macro-phases. |
| `proj_jogo` | orchestration | Runs game development (game-dev SDLC) with the game squad, from game jam to AAA. |
| `tab_pendencias` | orchestration | Creates and orders the WSJF backlog table (`TODO.md`). |
| `visual-design-director` | agent shortcut | High-fidelity visual design, rendered and checked on screen. |
| `dr-advogado` | agent shortcut | Brazilian legal work: case analysis, sourced research, legal drafts. |
| `dr-medico-perito` | agent shortcut | Medical-expert work: reports, causal nexus, damage and incapacity. |
| `dr-medico-psiquiatra` | agent shortcut | Forensic psychiatry: criminal responsibility, civil capacity, psychic damage. |
| `dr-medico-trabalho` | agent shortcut | Occupational medicine: occupational nexus, insalubrity, hazard pay. |
| `pericia-medica` | case orchestrator | Runs a medical-legal case with the quartet of medical-expert and legal agents. |
| `learning-designer` | agent shortcut | Instructional design: lessons, activities, quizzes, and course outlines. |
| `suporte-linux` | agent shortcut | Interactive Linux support: detects the distro first and asks before each command. |
| `watchcode` | operational | Watches the journal and coredumps during agent work and captures real crashes. |
| `autopilot` | operational | Leader-only switch for autonomous work in the current project (`--on`, `--sleep`, `--wake` or its alias `--awake`, `--yolo`, `--off`, `--status`); runs only when the leader types the command. |
| `manter_ligado` | operational | Keeps the connection alive with the lid closed and saves sessions at 5% battery (Linux with systemd only). |
| `eficacia` | operational | More useful work for less spend: a model-free system timer watches the sessions, and a manager or project session queues questions for the leader instead of blocking, and an in-session agent monitor (`--sessao`) (the timer needs systemd --user). |

Shortcuts such as `/bigtech:dr-advogado` and `/bigtech:learning-designer` call the agent of the same name, which also carries the `bigtech:` prefix (for example, the agent `bigtech:dr-advogado`).

### Commands and parameters

Type every command with the plugin prefix, as `/bigtech:<skill>`. A part in square brackets is optional, and `a|b` means one of the values. Six commands run only when you type them, and Claude never starts them on its own: `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`, `learning-designer` and `autopilot`. The other ten also start from a request in plain words that matches their description. The wiki page [Commands](https://github.com/petrinhu/bigtech_plugin/wiki/Comandos) has examples for each command.

| Command | Parameters | What the parameters do |
|---|---|---|
| `/bigtech:bigtech` | `[path or description]` `[--porte early\|scale\|bigtech]` `[--dispatch]` | The path or the description names the project to classify. `--porte` gives Cósimo a size hint, which he checks against the project's signals; the old value `solo` is read as `early`, with a warning. `--dispatch` dispatches the C-levels of the activation map without waiting for your approval. |
| `/bigtech:proj_software` | `[free text]` | No flags. The text says what software or feature to build. |
| `/bigtech:proj_jogo` | `[free text]` | No flags. The text says what game to make. |
| `/bigtech:tab_pendencias` | `--create`, `--show`, `--main`, `--reorder`, `--add`, `--drain`, `--audit`, `--fix` or `--add_tests_audit` | `--create` builds `TODO.md` in the order that minimizes rework. `--show` shows the whole table, done items included, and `--main` only what is pending. `--reorder` reorders the table and drains its INBOX section. `--add` brings a new item in through the intake pipeline, and `--drain` handles the leftover INBOX section. `--audit` checks the structure of `TODO.md` and only reads. `--fix` applies two mechanical fixes, as a dry run first and then each class only with your yes. `--add_tests_audit` adds the test and audit items you pick from the catalog. With no option, the skill maps your words, such as "o que falta", to an option. |
| `/bigtech:visual-design-director` | `[request or product]` `[--modo redesign\|greenfield]` `[--escopo tela\|fluxo\|produto]` `[--stack web\|qt\|desktop]` | `--modo redesign` is for a product that exists, and `--modo greenfield` for one still being planned. `--escopo` sets the size of the work: one screen, a flow or the whole product. `--stack` sets the target technology. |
| `/bigtech:dr-advogado` | `[request]` `[--resumir]` `[--tarefa resumo\|analise\|peca\|pesquisa\|tese\|parecer\|prazo]` `[--area civil\|penal\|trabalhista\|tributario\|...]` `[--arquivo path/to/records.pdf]` | `--resumir` gives a plain-language summary only, with no legal opinion, analysis, thesis or filing. `--tarefa` sets the kind of work: summary, analysis, filing, research, thesis, legal opinion or deadline. `--area` sets the area of law; the list is open. `--arquivo` names the file to read. |
| `/bigtech:dr-medico-perito` | `[request]` `[--resumir]` `[--tarefa parecer\|analise-laudo\|quesitos\|nexo\|dano\|impugnacao\|pesquisa]` `[--area previdenciaria\|erro-medico\|trabalhista\|psiquiatrica\|legal\|dpvat\|...]` `[--arquivo path/to/report.pdf]` | `--resumir` describes the document in plain language, with no opinion, causal link, grading or critique. `--tarefa` sets the kind of work: opinion, report analysis, questions to the expert, causal nexus, damage, challenge or research. `--area` sets the area of expertise; the list is open. `--arquivo` names the file to read. |
| `/bigtech:dr-medico-psiquiatra` | `[request]` `[--resumir]` `[--tarefa imputabilidade\|capacidade-civil\|incapacidade-psiquica\|dano-psiquico\|burnout\|eem\|laudo\|quesitos\|impugnacao]` `[--arquivo path/to/records.pdf]` | `--resumir` describes the document in plain language, with no opinion, diagnosis, causal link or conduct. `--tarefa` sets the kind of work: criminal responsibility, civil capacity, psychic incapacity, psychic damage, burnout, mental status exam (`eem`), report, questions or challenge. `--arquivo` names the file to read. There is no `--area`. |
| `/bigtech:dr-medico-trabalho` | `[request]` `[--resumir]` `[--tarefa nexo\|insalubridade\|periculosidade\|ler-dort\|documento\|quesitos\|impugnacao\|conformidade]` `[--arquivo path/to/ltcat.pdf]` | `--resumir` describes the document in plain language, with no opinion, causal link, classification or critique. `--tarefa` sets the kind of work: occupational nexus, insalubrity, hazard pay, repetitive strain injury (`ler-dort`), document, questions, challenge or compliance. `--arquivo` names the file to read, such as an LTCAT. There is no `--area`. |
| `/bigtech:pericia-medica` | `[case or goal]` `[--med_only]` `[--objetivo impugnar-laudo\|erro-medico-autor\|defesa-medico\|formular-quesitos\|viabilidade\|doenca-ocupacional\|insalubridade\|acidente-trabalho\|ler-dort\|imputabilidade\|capacidade-civil\|incapacidade-psiquica\|dano-psiquico\|burnout]` `[--arquivo path/to/records.pdf]` | `--med_only` delivers the medical examination only, and offers the lawyer at the end as an optional step. `--objetivo` sets the goal of the case, which, with the nature of the case, decides which doctors take part. `--arquivo` names the file to read. |
| `/bigtech:learning-designer` | `[topic or request]` `[--faixa crianca\|adolescente\|adulto]` `[--tempo 50min\|3h\|8sem]` `[--formato plano\|sequencia\|atividade\|avaliacao\|roteiro\|relampago\|curriculo]` | `--faixa` sets the audience: child, teenager or adult. `--tempo` sets the duration, in the form `--tempo 50min\|3h\|8sem` (weeks). `--formato` sets the deliverable: lesson plan, teaching sequence, activity, assessment with rubric, facilitation script, quick lesson or full curriculum. |
| `/bigtech:suporte-linux` | `[free text]` | No flags. The text describes the problem. |
| `/bigtech:watchcode` | `--on`, `--off`, `--status`, `pin` or `unpin` | `--on` starts watching the journal and the coredumps. While nothing is found, the watch makes no model call; a finding reaches the session at the next prompt event (a prompt you type, or the return of a background agent or task) or at the end of the turn, so an idle session sees it only then. The watch lasts until `--off` or the end of the session; `/clear` and switching with `/resume` also end it, with a notice. `--off` shows the summary and stops the daemon when no other session uses it. `--status` shows whether the watch is alive, with the summary so far and `[PINADO]` when the daemon is pinned. `pin` keeps the daemon up even when no session uses it, and what it finds then comes with the next `--on`; `unpin` undoes that. If the watch does not start, or the session has not loaded the delivery hook yet, `--on` answers `NÃO ARMOU` (not armed), with the reason; so does `pin` when the daemon does not start. The old forms `on`, `off` and `status` also work; `pin` and `unpin` have no `--` form. |
| `/bigtech:autopilot` | `[--on\|--sleep\|--wake\|--awake\|--yolo\|--off\|--status]` | Also typed as `/autopilot`. One or more options in one order, or none to see the state. Details in the next subsection. |
| `/bigtech:manter_ligado` | `--on`, `--off`, `--status` or `--limpar`; `--status` when you give none | `--on` registers the session and starts a guardian that keeps a closed lid from suspending the machine, alerts you at 20% battery and saves every registered session at 5%, without shutting the machine down. If the guardian does not start, the answer is `NÃO ARMOU` (not armed), with the reason. `--off` unregisters the session; the guardian stops with the last `--off`. `--status` shows whether it is armed. When the battery cannot be read, `--on` and an armed `--status` warn that the alert and the save will not happen. `--limpar` deletes the saved snapshots, after asking you. The old forms without `--` also work. With `MEMO_HEADLESS=1` in the environment when you run `--on` (off by default), at 5% it also runs `claude -p` with the optional `/memo_persistente` skill, which is not part of the plugin. Linux with systemd --user only. |
| `/bigtech:eficacia` | `--gerente`, `--projeto`, `--sessao`, `--sessao --off`, `--sessao --status`, `--status` or `--agents [N]`; `--status` when you give none | `--gerente` makes this session the manager of the others, checks the watch timer and offers to install it. `--projeto` makes the project session manage itself: it gathers the questions it foresees before you leave, and then keeps going. `--sessao` starts a monitor of the agents inside this session, with a check every 5 minutes for up to 7 days, ending with the session; `--sessao --off` stops it and `--sessao --status` shows it. `--sessao --tick` is the check that the cycle sends itself, not a command to type. `--status` shows the availability and the waiting time of each session in the last 24 h. `--agents N`, with N from 0 to 10, sets a minimum of agents working at the same time, for this session only. It is off by default, `0` turns it off, and it counts only when you type it as the whole prompt. Below the minimum, a turn that ends is sent back, asking Claude to launch agents for work that really exists or to give a reason: once per prompt you type, and again each time the count of agents reaches the minimum and drops. A prompt fired by a timer does not count as typed. `--agents` with no number shows the minimum and the last outcomes, and `--agentes` is an alias. The wiki page [eficacia](https://github.com/petrinhu/bigtech_plugin/wiki/Skill-eficacia) has the details. The old forms `gerente`, `projeto` and `status` also work. The sleep that queues the questions comes from `/bigtech:autopilot --sleep`. |

The `eficacia` skill also ships a terminal script with no model, `vigia.sh`; its subcommands are on the wiki page.

#### `/bigtech:autopilot`: autonomous work in the current project

A switch for autonomous work that only you turn on, by typing the command. While it is on, reversible choices inside the requested scope no longer come to you: the C-level of the topic decides each one after research, and the session records it in the project's decision log before acting. Everything else still comes to you, by question or, while the project sleeps, through the queue. It works in any folder, with or without git, on Linux (WSL included) and macOS only, except the folders it refuses outside git (`ROOT_NOT_ALLOWED`), such as `/`, `HOME`, the config folder and `/etc`; see **Where it works**.

```
/bigtech:autopilot --on
/bigtech:autopilot --sleep
/bigtech:autopilot --wake
/bigtech:autopilot --status
/bigtech:autopilot --off
```

| Option | What it does |
|---|---|
| `--on` | Turns it on with no time limit, until `--off`. It writes the four default scopes: `push` (publish commits to any branch, the default branch included, with no forced push, ref deletion, mirror or prune), `merge` (merge into a branch that is not the default one), `tag` (create and publish a new tag or release, never move or delete a published one) and `clean` (only the removals that a cleanup utility outside the plugin, `$HOME/.claude/hooks/autonomo_clean.py`, accepts; without it, `clean` allows nothing). In a folder without git, only `clean` applies. From yolo, it ends the yolo window at once. From sleep, it wakes the project: as with `--wake`, the note says `Fila devida`, and the queue waiting for you is delivered at once. |
| `--sleep` | The project sleeps for 10 h: the session never stops to ask you. Its questions and permission requests go to the queue, and it moves on to work that does not depend on them. After 10 h the flag reads as on, and the queue waits for `--wake`. Typing it again restarts the 10 h. From yolo, it ends yolo and starts the sleep. The scopes stay as they were. |
| `--wake`, `--awake` | Back to on if the project was sleeping, even after the 10 h have lapsed. Only then is the queue due: the note adds `Fila devida: a sessão acordou; entregue a fila do eficacia antes de seguir (seção 2).`, and the skill delivers the queue, first this project's items, then the items with no project. The questions come to you in batches of up to 4, the recommended option first, and the skill lists the decisions still marked `a ratificar` in the decision log. Items of other projects stay queued. With no sleep to end, the note says `Resultado: sem mudança.`, and nothing is delivered. |
| `--yolo` | For 8 h, the flag records eight irreversible classes and grants six: `force-push` (any branch, the default branch included, and deleting it), `history-rewrite` (rewriting published commits, and moving or deleting a published tag, which also needs `tag`), `data-delete` (data that cannot be regenerated, `gh repo delete` included), `deploy-irreversible` (a production change with no rollback), `merge-main` (merging into the default branch) and `install` (installing, removing or updating software or a model). `legal` (acts with legal effect in your name) and `secret-key` (credentials) stay with you at every level. For each action, the C-level of the topic decides after research and records the decision, with its rollback plan, in the decision log before acting, and a specialist agent executes it. Refused while the project sleeps; `--wake --yolo` works. The refusal (`YOLO_EM_SONO`) holds even after the 10 h of sleep have lapsed, when the banner and `--status` already show on, because the prompt hook decides from the stored state, which keeps the sleep until `--wake` or `--on`. Typing it again restarts the 8 h. After 8 h, the flag reads as on. Outside git, `force-push`, `history-rewrite` and `merge-main` drop out. |
| `--off` | Deletes the flag, and the session goes back to your normal rules. It is an order like the others: you must type it, and it passes the same origin check. If it is refused, run from a terminal outside Claude Code `python3 "$HOME/.claude/hooks/autonomo_mode.py" off --projeto "<main root>"`, which deletes only this project's flags, or `python3 "$HOME/.claude/hooks/autonomo_mode.py" off --tudo`, which deletes every flag and every one-shot cleanup token. That tool lives outside the plugin; without it, delete the flag file from that terminal, and `--status` gives its name. |
| `--status`, or no option | Shows the state and writes nothing: the level, the sleep, the scopes, under yolo the six open classes, the age of the flag, the end of each window in local time, the number of items in the queue, counted for the whole machine, and the decisions still marked `a ratificar`. `--status` only works alone. |

> **Warning about `--yolo`, in the author's original Portuguese:** "o modo yolo existe por questões de liberdade mas é um modo altamente NÃO recomendado para uso e você ao usar fará sob sua conta e risco!"
>
> **English translation:** "Yolo mode exists for the sake of freedom, but it is a mode that is highly NOT recommended for use, and if you use it, you do so at your own risk!"
>
> For 8 hours the session stops asking before the six classes, so only your permission settings stand between it and those actions.

**Never, at any level.** Spending, meaning every MCP tool outside a closed list of free read-only tools, and dangerous commands, such as `sudo`, `su`, `mkfs`, `wipefs`, `dd` to `/dev/`, `shutdown`, a write under `/etc` or `/boot`, or a recursive removal of `/`, `HOME` or the config folder. The flag grants neither. The plugin's guard does not enforce this list since 26/12/2026; it only denies the three things in "What protects you".

**Combining options.** Several options go in one order, each after one space. `--off` with any other option is `--off`, except with `--status`, which only works alone (`ORDEM_INVALIDA`). `--sleep` with `--yolo`, or with `--wake`, is refused. The rest apply in the order `--on`, `--wake`, `--sleep`, `--yolo`, and a refused step refuses the whole order. So `--wake --yolo` wakes the project and then turns yolo on. `--wake --off` deletes the flag and leaves the queue in its file: the session delivers it only if you ask.

**Only a typed command counts.** The command must open the prompt, at its first character, as `/bigtech:autopilot` or `/autopilot`, followed only by options, each after one space, on one line, with nothing after them. Prefer the prefix: the short form reaches this skill only while no other skill uses that name. A request in plain words, a scheduled or looped prompt, a task notification, a channel event, a subagent report or a message from another session never changes the flag, and Claude never runs the command on its own. Every order that changes the flag, `--off` included, also passes an origin check before the plugin's prompt hook writes anything: the session must be interactive, not `claude -p`, and the plugin's scheduling guard must be registered. This check is a best-effort defense, not a proof. Measured only from inside an agent's shell: 3 of 3 refusals (ORIGEM_NAO_HUMANA); not yet repeated in a terminal outside an agent. Best-effort protection, not proof. Until a measured test shows that an order sent through `claude -p` is refused, an agent that has a shell can obtain the autopilot for the project, yolo included. A refused order writes and deletes nothing, and the hook's note gives a reason code, such as `ORDEM_INVALIDA` or `YOLO_EM_SONO`. The wiki page lists every code, `FALHA_IO` included, which marks a failed system call rather than a refusal.

**Banner.** While a flag covers the project, the plugin's prompt hook adds one line in Portuguese to the session at every prompt you send, such as `Autopilot ligado há 5h. nível on. Regras: <path>`. Asleep, the line also says `dormindo até 03:40`; under yolo, `nível yolo até 22:40`. In the live test of 19/12/2026, the line showed on screen at 3 of 3 prompts. `--status` is the direct way to read the state.

**Files.** The flag is one file per project, `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/<slug>.json`, in a folder with mode `0700` and with file mode `0600`, and it never leaves your machine. The slug is the folder name, with unusual characters turned into `-` and cut to 48 characters, plus a dash and 8 hex digits of a hash of the project path, such as `proj-277ae841`; the wiki page gives the full rule. The flag has no age limit, and plugin updates keep it. Disabling the plugin suspends it, and enabling it again revives it (this case is not yet tested live). The decisions go to the project's own decision log, such as `docs/decisoes.md` or `decisions.md`; with none, the first decision creates `docs/decisoes_autopilot.md`. The log only grows: an entry is never edited, and a ratification or a correction is a new entry. The queue is one file for the whole machine, `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/fila.md`, with the project root on each item.

**Where it works.** In a git repository, the flag covers the main worktree, the linked worktrees and the subfolders, but not a nested repository, a parent repository or a submodule; bare repositories and separate git dirs are not supported. Outside git, it covers the folder where you typed the order and its subfolders outside any repository. There only `clean` applies, and yolo leaves out `force-push`, `history-rewrite` and `merge-main`. Outside git, the order is refused (`ROOT_NOT_ALLOWED`) at `/`, at `HOME` and its ancestors, inside the config folder, and in system or shared folders outside `HOME`, such as `/etc`, `/usr`, `/var`, `/tmp` and `/opt`. If you create a repository later in a flagged folder, type `--on` again at its root to get the git scopes. On Windows, native or through Cygwin or MSYS, every order is refused with `Autopilot não suportado nesta plataforma; nada foi gravado.`

**What protects you.** The flag grants no permission by itself. Without gates that read it, every action that needs your permission still needs it, and only how the session decides changes; while the project sleeps, those requests are denied and queued instead of shown. The plugin ships no such gate. No flag lifts a deny rule of your settings. A guard of the plugin, `hooks/autopilot_guarda.py`, runs before every tool call and only denies three things, with or without a flag: writes to the flag folder, carrying the `/autopilot` order to another run (a scheduling or messaging tool, `claude -p`, or typing into a terminal), and running the flag writer through Bash. It does not deny spending or dangerous commands. Its analysis is static and has declared limits, listed under Security in the 2.5.0 entry of [CHANGELOG.md](./CHANGELOG.md). The two autopilot hooks have time limits: 30 s for the prompt hook, `hooks/autopilot_cmd.py`, and 10 s for the guard. If the guard runs past its limit or fails to start, Claude Code lets the call through; see [SECURITY.md](./SECURITY.md).

### Agents

#### C-level (12)

| Agent | Role | Domain |
|---|---|---|
| `celso-ceo` | CEO | Strategy and arbitration |
| `capitolino-cpo` | CPO | Product and design |
| `caetano-cto` | CTO | Product engineering |
| `camilo-cmo` | CMO | Marketing and go-to-market |
| `cosmo-coo` | COO | Cross-functional execution |
| `narciso-ciso` | CISO | Security |
| `candido-cdo` | CDO | Data, analytics, and ML |
| `caio-caio` | CAIO | AI as a capability |
| `confucio-cfo` | CFO | Finance and budget |
| `cicero-cro` | CRO | Revenue and sales |
| `claudio-clo` | CLO | Legal (general counsel) |
| `cosimo-chief-of-staff` | Chief of Staff | Pipeline routing, anti-over-engineering |

#### Operational (59)

**Engineering (15):** `software-architect`, `tech-lead`, `backend-engineer`, `frontend-engineer`, `mobile-engineer`, `embedded-firmware-engineer`, `hardware-engineer`, `linux-diag`, `devops-sre`, `performance-engineer`, `network-engineer`, `network-security-engineer`, `security-engineer`, `qa-engineer`, `release-manager`.

**Data and AI (4):** `data-engineer`, `data-scientist`, `ml-engineer`, `applied-ai-engineer`.

**Product, UX, and Design (8):** `product-manager`, `business-analyst`, `ux-researcher`, `ux-ui-designer`, `visual-design-director`, `ux-writer`, `accessibility-specialist`, `art-director`.

**Management and People (3):** `engineering-manager`, `scrum-master`, `engineering-coach`.

**Marketing, Growth, and Revenue (7):** `content-seo`, `pr-comms`, `growth-engineer`, `community-manager`, `customer-success`, `revenue-ops`, `product-marketing-manager`.

**Support, Docs, Legal, Education, and i18n (7):** `support-engineer`, `technical-writer`, `compliance-legal`, `internal-auditor`, `i18n-l10n-specialist`, `revisor-textual`, `learning-designer`.

**Game development (11):** `game-producer`, `lead-game-designer`, `economy-designer`, `level-designer`, `narrative-designer`, `narrative-writer`, `gameplay-engineer`, `engine-graphics-programmer`, `game-animator`, `3d-artist-rigger`, `audio-designer-composer`.

**Medical-expert and legal (4):** `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`.

When invoked, 63 of the 71 agents run a pre-flight check on the backlog table (`TODO.md` at the root): the 12 C-level agents require it as a precondition in the activation map; 51 operational agents flag it if missing and proceed with the task. The other 8 skip this check: `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`, `learning-designer`, `linux-diag`, `narrative-writer`, and `revisor-textual`.

### Hooks

| Hook | Event | Function |
|---|---|---|
| `tdd_guard.py` | PreToolUse (Write\|Edit) | TDD guard-rail: blocks code outside the red, green, refactor cycle. Opt-in per project. |
| `tdd_runner.py` | PostToolUse (Write\|Edit) | Runs the test suite after the edit and reports the result to the TDD cycle. |
| `bigtech_session_init.py` | SessionStart | Injects the manuals' path into the context (docs-bootstrap), warns if `caveman` is active, and warns about recommended dependencies that are missing. |
| `bigtech_porte_reminder.py` | SessionStart | With the `.bigtech-porte` marker at the project root, anchors bigtech operating mode at session start and cites the recorded size. Without the marker, on a code project (one with a build file or manifest, such as `package.json` or `pyproject.toml`), it reminds you to classify the size with `/bigtech:bigtech`. Silent otherwise. |
| `tab_pendencias_reminder.py` | SessionStart, UserPromptSubmit | Session-length reminder for the backlog table. On SessionStart it records when the session started; on UserPromptSubmit, once per session, if the project has the `.bigtech-porte` marker and a `TODO.md` and the session has run for more than 2 hours, it reminds you to mark delivered items in the `Status` column and to reorder through `/bigtech:tab_pendencias --reorder` only when priorities change. The time limit, or turning the reminder off, goes in an optional `.tab-staleness.json` at the project root. It only reminds, never blocks or reorders. |
| `skills/tab_pendencias/tools/hooks/tab_pendencias_reminder.py` | SessionStart, UserPromptSubmit | Freshness signals of the backlog table, from the `tab_pendencias` skill. On SessionStart: a `git` repository without `TODO.md` (suggests `/bigtech:tab_pendencias --create`), a table with pending or in-progress items that has not been touched for several commits or days (measured with read-only `git`), an INBOX that needs triage, items piling up while waiting for verification, decisions waiting for you that have aged, and unfinished intake-journal entries. On UserPromptSubmit: new notes in `inbox/` written by another session. Thresholds go in the `[signals]` section of an optional `.tab_pendencias.ini` next to `TODO.md`. It only reminds, never blocks or reorders. |
| `bigtech_reinforce.py` | UserPromptSubmit | Reinforces bigtech mode and routes natural-language activation to `/bigtech:bigtech`. Marker-scoped, noise-resistant. |
| `skills/eficacia/bin/hook_lider_dormindo.sh` | PreToolUse (AskUserQuestion) | From the `eficacia` skill. While the session's project sleeps under the autopilot (`/autopilot --sleep`), it denies the question, writes it with its options and the project root to a local queue, and tells the agent to take a technical doubt to the C-level of the domain or to switch to other work. Otherwise, or if reading the autopilot flag fails, it exits silently. |
| `skills/eficacia/bin/hook_permissao.sh` | PermissionRequest | From the `eficacia` skill. While the session's project sleeps, it denies the permission request, writes the tool and a short summary (the program and subcommand of a command, or the path of a file) to the same queue, and tells the agent to switch to other work. Otherwise, or if reading the autopilot flag fails, it exits silently and the request reaches you as usual. |
| `skills/eficacia/bin/hook_fim_turno.sh` | Stop | From the `eficacia` skill. While the session's project sleeps, it blocks the end of the turn once and points the agent to an item in `TODO.md` that does not depend on the pending answer or, when the choice is reversible, to the recommended option on a branch of its own, with no merge; if nothing is left, the agent may stop. The next attempt to stop goes through (`stop_hook_active`), so there is no loop. It also calls `hooks/agentes_minimo.py`: in a session where you typed `/bigtech:eficacia --agents N`, a turn that ends below that minimum of agents is sent back once per prompt you type, and again each time the count reaches the minimum and drops. The next end of turn records the outcome; a reply that already carries the reason is only recorded. Last, where `watchcode` is on, it calls `hooks/watchcode_entrega.py`: a finding not delivered yet also blocks the end of the turn, so that the session sees it. The answer is always a single decision. With no sleep, no minimum and no finding, it exits silently; a failure to read the autopilot flag counts as awake. |
| `hooks/autopilot_cmd.py` | UserPromptSubmit | Autopilot prompt hook and the only writer of the autopilot flag. It applies a `/autopilot` order typed by the leader (`--on`, `--sleep`, `--wake` or its alias `--awake`, `--yolo`, `--off`, `--status`) and notes the outcome in the context. While a flag covers the project, it adds the autopilot banner to every prompt. Without a flag and without an order, it stays silent. |
| `hooks/autopilot_guarda.py` | PreToolUse (all tools) | Autopilot guard. It only denies, never allows, with or without a flag: writes to the flag folder, the `/autopilot` order sent to a scheduling, messaging or terminal tool, to a scheduling command such as `crontab`, or to another `claude`, and running the flag writer through Bash. The limits are in [SECURITY.md](SECURITY.md). |
| `hooks/agentes_minimo.py` | UserPromptSubmit, PreToolUse (all tools) | From the `eficacia` skill: the minimum of agents per session. On a prompt, it records `/bigtech:eficacia --agents N` typed by you, after the same origin check as the autopilot, and re-arms the charge at every prompt you type. The Stop hook above calls it for the charge itself, with no entry of its own; a turn that ends at or above the minimum also re-arms the charge. Before every tool call, it only denies, never allows: writes to its state folder, running it through Bash, and the order sent to a scheduling, messaging or terminal tool, to a scheduling command such as `crontab`, or to another `claude`. Without the order in the session, its prompt and Stop parts stay silent. |
| `hooks/watchcode_entrega.py` | UserPromptSubmit | From the `watchcode` skill, Linux only. In a session where the watch is on, it hands over the crashes that the daemon found, red ones first, and says when the watch has stopped. The Stop hook above calls it too, with no entry of its own. Without the watch, it leaves a small mark that `--on` checks and stays silent: one process of about 15 ms per prompt event, in parallel with the other hooks, and no tokens. |
| `skills/watchcode/bin/hook_fim_sessao.sh` | SessionEnd | From the `watchcode` skill, Linux only. When a session ends, it deletes the files that `watchcode` kept for it. If the watch was on, it also stops the daemon, unless another session uses it or it is pinned, and on `/clear` and on switching with `/resume` it tells you that the watch ended. With the watch off, it works silently. |

The plugin declares 18 hook entries across 7 events (SessionStart, UserPromptSubmit, PreToolUse, PermissionRequest, Stop, PostToolUse, and SessionEnd), served by 15 scripts (11 in Python and 4 in bash); the smoke test checks each one. The sleep belongs to one project, not to your user: the three `eficacia` hooks act only in the sessions working in that project, meaning a git repository and its linked worktrees or, outside git, the folder where you typed the order and its subfolders outside any repository. The queue they write is one file for the whole machine, with the project root on each question and permission request. The minimum of agents and the `watchcode` watch belong to one session instead: each acts only in the session where you turned it on.

### Compatibility

**Platform.** Works on Linux, macOS, and Windows (native or WSL), but the `autopilot` skill runs only on Linux (WSL included) and macOS: on Windows, native or through Cygwin or MSYS, it refuses every order and writes nothing. The minimum of agents of the `eficacia` skill (`--agents N`) also works only on Linux and macOS; on Windows the order records nothing. The governance and TDD hooks are pure Python and run cross-platform; the hard prerequisite on Claude Code is `python3` 3.11 or newer on the PATH (see [Claude Code (native plugin)](#claude-code-native-plugin), notably the Windows note). The three hooks of the `eficacia` skill run with `bash` and also call `python3`; the skill's timer needs Linux with systemd (`systemctl --user`). The two hooks of the `watchcode` skill do nothing outside Linux. When the `tab_pendencias` skill plans tests or audits that need external tools, each tool is offered for installation with your confirmation, using the command that fits your OS (apt/dnf/brew/winget/choco/scoop) and preferring cross-platform managers (pip/uv, cargo, npm). Nothing is installed silently.

**Built for Claude Code (Anthropic).** The official install path is the Claude Code plugin/marketplace format (life-cycle hooks, skills, subagent protocol). Other assistants or code CLIs (Gemini CLI, GitHub Copilot CLI, OpenAI Codex, Cursor, Aider, etc.) are not supported without their own adaptation.

**Possible conflict with the `caveman` plugin.** `caveman` compresses communication and can interfere with this plugin's mode reinforcement and routing. The session hook warns you if it detects both active at the same time. Whether to keep `caveman` is your decision; if you keep both, make sure requests for the constellation still reach `/bigtech:bigtech`.

### Model and effort

The agents ship with `model: inherit`: each one runs on the model of the thread that dispatches it, so the model choice follows your session and your own instructions. If your instructions define how models and effort are chosen, they take precedence over this plugin.

To pin a model for one agent, edit the `model` field in the header of `agents/<slug>.md` (accepted values: `inherit`, `opus`, `sonnet`, `haiku`) and adjust the effort level with `/effort`. The file is in the folder that `claude plugin list --json` shows as `installPath`, and an update of the plugin undoes the edit.

### Documentation

**Wiki (beginner-friendly, didactic):** the [project Wiki](https://github.com/petrinhu/bigtech_plugin/wiki) has one page per agent, hook, and skill (the three `eficacia` hooks are explained on the skill's page), plus a glossary, an installation guide, and a step-by-step usage guide.

The governance manuals ship with the plugin in `docs/house/` and are injected into the session context:

- `docs/house/ORG.md`: governance manual for the constellation (RACI, sizes, pipeline routing).
- `docs/house/pipeline_release_1.0.md`: 12-phase release pipeline, from idea to 1.0.
- `docs/house/lideranca_pipeline_release.md`: C-level leadership theory and the named constellation.
- `docs/house/TOOLING.md`: catalog of free/open-source (FOSS) tools per agent.
- `docs/house/`: quality contract, tests, agile, deploy checklist, and audits.
- `docs/principles/`: architecture principles, agile methodology, anti-patterns, and hardware limits.

### Security

The hooks run code on your machine, and `tdd_runner` may run the test command declared by the project you open (trust parity with `make test`/`npm test`). Before using it with third-party repositories, read [SECURITY.md](./SECURITY.md): trust model, opt-in, and how to disable.

The three hooks of the `eficacia` skill act while a project sleeps under the autopilot (`/autopilot --sleep`), and then only in the sessions working in that project. Its Stop hook also applies a minimum of agents, but only in a session where you typed `/bigtech:eficacia --agents N`. The skill's timer is installed only with your yes and stays installed if you remove the plugin, so run the skill's `vigia.sh remover` first. [SECURITY.md](./SECURITY.md) has the details.

> **TDD mode runs a project-defined command as a shell.** The PostToolUse hook `tdd_runner` is opt-in: it only activates when the project you open contains a `.claude/tdd-guard.json` file. When it is active, the `fast_command`/`test_command` declared in that file is executed as a shell command after each edit. Treat `.claude/tdd-guard.json` as trusted code (the same trust you give to a `make test`/`npm test` target), and do not turn on TDD mode in an untrusted third-party repository without first inspecting that command. Prefer pointing `test_command` at an isolated executor (container or sandbox) with a process limit; run it on the host only where your rules allow.

### License

Distributed under the [Apache-2.0](./LICENSE) license.

---

## Português

> Estruture qualquer projeto como uma empresa de produto digital: uma constelação de 71 agents (12 C-level + 59 operacionais), 16 skills e hooks de governança e TDD. Dimensionável de **early** passando por **scale** até **bigtech** (alias depreciado: `solo` → `early`).

### Bem-vindo, líder supremo

Você, que instala e opera este plugin, é o **líder supremo desta organização: o CEO da sua bigtech.** A constelação C-level (Celso/CEO inclusive) propõe e executa, mas **a palavra final é sempre sua.**

Decisões de altíssimo valor (arquitetura macro, escopo, stack, go/no-go, deploy irreversível, gasto, qualquer escolha difícil de reverter) são suas. Diante de dúvida ou de mais de uma opção viável, os agents não decidem sozinhos: eles perguntam (a opção recomendada vem primeiro). O time trabalha para você.

### O que é

`bigtech` empacota uma organização completa de produto e engenharia em forma de plugin para o Claude Code:

- **71 agents.** 12 C-level (estratégia, produto, engenharia, marketing, operações, segurança, dados, IA, finanças, receita, jurídico, chief of staff) e 59 operacionais que executam o trabalho, incluindo o time de desenvolvimento de jogos e os agents médico-periciais.
- **16 skills.** Skills de orquestração (`/bigtech:bigtech`, `/bigtech:proj_software`, `/bigtech:proj_jogo`, `/bigtech:tab_pendencias`), atalhos de agent (`/bigtech:dr-advogado`, `/bigtech:dr-medico-perito`, `/bigtech:dr-medico-psiquiatra`, `/bigtech:dr-medico-trabalho`, `/bigtech:learning-designer`, `/bigtech:suporte-linux`, `/bigtech:visual-design-director`), o orquestrador de caso `/bigtech:pericia-medica` e quatro skills operacionais: `/bigtech:watchcode`, `/bigtech:manter_ligado`, `/bigtech:eficacia` e `/bigtech:autopilot`. `github-gossips` saiu do plugin e continua disponível fora dele.
- **Hooks de governança e TDD.** Guard-rail de testes (red, green, refactor), lembrete de classificar o porte do projeto, reforço do modo de operação, bootstrap dos manuais na sessão e a trava "líder dormindo" da skill `eficacia`, que põe perguntas e pedidos de permissão numa fila em vez de deixar a sessão parada à sua espera.

O princípio central: **o processo se adapta ao porte do projeto, nunca o contrário.** Um CLI de 200 linhas não chama o time inteiro. O Chief of Staff classifica o porte e liga só o necessário, prevenindo over-engineering.

**Portes canônicos:** `early` | `scale` | `bigtech`. Headcount é nota auxiliar, não valor de porte. Legado `--porte solo` e marcador `porte=solo` normalizam para `early` (piso sempre early).

### Instalação

Instale no **Claude Code** (plugin nativo). Cada passo abaixo é um comando que você roda no terminal.

#### Claude Code (plugin nativo)

**Pré-requisito:** `python3` 3.11 ou mais novo no PATH (`python3 --version`). Os hooks são invocados como `python3`.

- **Linux:** em geral já presente; senão `sudo apt install python3` (ou `dnf` / `pacman` / `zypper`).
- **macOS:** `brew install python` ou o instalador do [python.org](https://www.python.org/downloads/); o `python3` das Xcode Command Line Tools ainda é o 3.9, antigo demais.
- **Windows (nativo):** o Python da Microsoft Store registra o alias `python3` (recomendado). O instalador do python.org pode oferecer só `python`/`py`; nesse caso, baixe o [`python3.cmd`](bin/python3.cmd) para uma pasta do seu PATH (ele encaminha o `python3` para o `py`), ou use o **WSL**.

#### Python 3.11 ou mais novo

Confira no terminal comum (fora do Claude Code):

```bash
python3 --version
```

Se aparecer `Python 3.11` ou mais novo, como `Python 3.12.3`, está pronto; vá para [Dependências recomendadas](#dependências-recomendadas). Se aparecer uma versão mais antiga, como no Ubuntu 22.04 (3.10) ou no Debian 11 (3.9), instale o 3.11 ao lado do Python do sistema: no Ubuntu 22.04, pelo PPA deadsnakes ou pelo uv; no Debian 11, pelo uv ou pelo pyenv.

Não troque o `/usr/bin/python3` do sistema (por exemplo, com `update-alternatives`): ferramentas do próprio Ubuntu e do Debian dependem do Python padrão. Os caminhos abaixo mudam o `python3` só para o seu usuário.

##### Ubuntu 22.04 com o PPA deadsnakes

```bash
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.11
```

O PPA instala o comando `python3.11` e não mexe no `python3`, que continua no 3.10. Para os hooks acharem o 3.11 pelo nome `python3`, crie um link na pasta de programas do seu usuário (este passo não está na página do PPA):

```bash
mkdir -p ~/.local/bin
ln -s /usr/bin/python3.11 ~/.local/bin/python3
```

O `~/.profile` padrão do Ubuntu põe `~/.local/bin` no começo do PATH quando você entra na sessão, se a pasta já existir. Se você acabou de criá-la, encerre a sessão do Ubuntu e entre de novo.

##### Ubuntu 22.04 ou Debian 11 com o uv

O uv baixa um Python já compilado, sem `sudo`. Instale o uv:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Sem `curl`, use `wget -qO- https://astral.sh/uv/install.sh | sh`. Depois, abra um terminal novo e instale o 3.11:

```bash
uv python install 3.11 --default
```

O `--default` põe em `~/.local/bin` os comandos `python3` e `python`, além do `python3.11`; sem ele, você só ganha o `python3.11`. A documentação do uv marca essa opção como experimental, e o uv pode mostrar um aviso disso. Se `~/.local/bin` não estiver no PATH, rode `uv python update-shell` e abra outro terminal.

##### Debian 11 com o pyenv

O pyenv compila o Python a partir do código-fonte. Primeiro, instale as dependências de compilação (a lista já traz o `curl` e o `git`, que o instalador do pyenv usa):

```bash
sudo apt update; sudo apt install make build-essential libssl-dev zlib1g-dev \
libbz2-dev libreadline-dev libsqlite3-dev curl git \
libncursesw5-dev xz-utils tk-dev libxml2-dev libxmlsec1-dev libffi-dev liblzma-dev libzstd-dev
```

Instale o pyenv, configure o shell e reinicie-o:

```bash
curl -fsSL https://pyenv.run | bash
~/.pyenv/bin/pyenv init --install
exec "$SHELL"
```

Instale o 3.11 e deixe-o como padrão do seu usuário:

```bash
pyenv install 3.11
pyenv global 3.11
```

##### Conferir no fim

Abra um terminal novo e rode `python3 --version` de novo: deve aparecer algo como `Python 3.11.18`. Se o Claude Code estava aberto, feche-o e abra de novo a partir desse terminal, para os hooks usarem o `python3` novo.

##### Fontes

Comandos conferidos nas páginas oficiais em 03/12/2026.

- [PPA deadsnakes no Launchpad](https://launchpad.net/~deadsnakes/+archive/ubuntu/ppa)
- [`~/.profile` padrão do Ubuntu 22.04](https://git.launchpad.net/ubuntu/+source/bash/plain/debian/skel.profile?h=ubuntu/jammy)
- uv: [instalação](https://docs.astral.sh/uv/getting-started/installation/), [instalar Python](https://docs.astral.sh/uv/guides/install-python/) e [comandos `python3` e `python`](https://docs.astral.sh/uv/concepts/python-versions/#installing-python-executables)
- pyenv: [instalação e configuração do shell](https://github.com/pyenv/pyenv#installation), [versão pelo prefixo](https://github.com/pyenv/pyenv#prefix-auto-resolution-to-the-latest-version) e [dependências de compilação](https://github.com/pyenv/pyenv/wiki#suggested-build-environment)

#### Dependências recomendadas

**As dependências recomendadas não são obrigatórias:** o bigtech funciona sem elas, mas com menos recursos. Para ter todas, instale o pacote completo, `bigtech-completo`, que traz tudo de uma vez. Se você recusar as dependências, saiba o que deixa de funcionar:

- **Sem `superpowers`:** o `/bigtech:proj_software` e o `visual-design-director`, quando rodam na conversa principal (não num agent), perdem o brainstorming (a conversa para fechar um pedido ambíguo), o plano escrito e o ciclo de testes antes do código (TDD). Os agents de engenharia continuam funcionando, só sem essa referência.
- **Sem `playwright`:** a sessão não controla o navegador (abrir página, clicar, tirar captura de tela). O `accessibility-specialist` perde a verificação no navegador. Com ele, o pacote `@playwright/mcp` é baixado da internet toda vez que o servidor dele inicia; sem rede, não há navegador.
- **Sem `frontend-design`:** o design de interface usa só os princípios já embutidos nos agents de frontend e de design visual. Perde-se a versão atualizada da skill. O impacto é pequeno.

**Como instalar.** Primeiro adicione os marketplaces (as lojas de onde os plugins vêm), depois instale o pacote. Se um marketplace já estiver adicionado, pule a linha dele:

```
claude plugin marketplace add anthropics/claude-plugins-official
claude plugin marketplace add https://github.com/petrinhu/bigtech_plugin
claude plugin install bigtech-completo@petrinhu
```

**Para recusar as dependências**, instale só o núcleo, depois da segunda linha acima. Nenhuma dependência vem junto:

```
claude plugin install bigtech@petrinhu
```

**Limites que você precisa conhecer:**

- Se o pacote completo for instalado sem os marketplaces acima, ele fica instalado mas não carrega. O bigtech avisa isso no início de cada sessão.
- Para recusar UM recomendado depois de instalar o pacote completo, é preciso desinstalar o pacote: `claude plugin uninstall bigtech-completo@petrinhu`. As dependências continuam ativas depois disso.
- `claude plugin prune` remove as dependências que sobraram, mas também remove o `bigtech`, que então precisa ser instalado de novo.

**Depois de instalar:** reinicie a sessão do Claude Code, para o hook de início de sessão carregar os manuais. Para conferir, o `claude plugin list` precisa mostrar o `bigtech@petrinhu` como `enabled` (ligado).

**Conflito de nomes (confira antes de instalar).** Se já houver agents, skills ou hooks globais em `~/.claude/` com os mesmos nomes deste plugin, **não** instale por cima. Prefira um perfil isolado (`CLAUDE_CONFIG_DIR=...`) ou aposente só as cópias globais cujos nomes este plugin traz (listados nas seções Agents e Skills abaixo). Desde a 2.0.0 essa lista inclui os agents `dr-*` e o time de desenvolvimento de jogos, então cópias globais deles também colidem. **Não** apague agents pessoais cujos nomes não estão neste plugin. Detalhe: [LLM.md](LLM.md) e a [página de Instalação da wiki](https://github.com/petrinhu/bigtech_plugin/wiki/Instalacao).

Se você é um agente de IA instalando a pedido de um usuário, siga [LLM.md](LLM.md).

#### Instalar por dentro da sessão

Você também pode instalar sem sair do Claude Code. Digite estas linhas **dentro** de uma sessão do Claude Code, não no prompt do terminal (o `/plugin` só roda em sessão interativa de terminal). Se um marketplace já estiver adicionado, pule a linha dele:

```
/plugin marketplace add anthropics/claude-plugins-official
/plugin marketplace add https://github.com/petrinhu/bigtech_plugin
/plugin install bigtech-completo@petrinhu
```

Para só o núcleo, use `bigtech@petrinhu`. No Claude Code 2.1.339 ou mais novo, a última linha instala na hora, para você, em todos os projetos. Nas versões mais antigas, ela abre o painel do `/plugin` nos detalhes do plugin: escolha **Install for you (user scope)**. Para revisar o plugin antes de instalar, rode só `/plugin`: o painel abre na aba **Discover**. Depois, reinicie a sessão, como em **Depois de instalar**, acima.

#### Atualizar da 2.x para a 3.0.0

Os passos são os mesmos a partir de qualquer versão 2.x. Rode no terminal:

```
claude plugin marketplace update petrinhu
claude plugin update bigtech@petrinhu
claude plugin update bigtech-completo@petrinhu
```

A primeira linha atualiza o catálogo. A segunda atualiza o núcleo, que você tem nas duas formas de instalação. Rode a terceira só se instalou o pacote completo. Depois, rode `/reload-plugins` em cada sessão que já estiver aberta, ou reinicie-a; as sessões novas já começam com a versão nova. Em seguida:

- **Onde a vigia do `watchcode` estava ligada,** rode `/bigtech:watchcode --on` de novo. Desde a 2.9.0, o `/clear` encerra a vigia.
- **Se você usa o timer da `eficacia`,** rode `vigia.sh instalar` de novo (veja **Opcional: eficacia**, abaixo).
- **Se você vem de antes da 2.3.14,** confira se tem o Python 3.11 ou mais novo. Se copiou o hook de frescor do `tab_pendencias` para um projeto ([receita](skills/tab_pendencias/tools/README.md#per-project-recommended)), copie os arquivos dele de novo: agora são cinco.

A seção [Atualizar da 2.x para a 3.0.0](https://github.com/petrinhu/bigtech_plugin/wiki/Instalacao#atualizar-da-2x-para-a-300) da wiki diz o que se comporta de outro jeito, quais agents podem perder a lista de tarefas da sessão, como voltar a uma versão anterior e como ligar a atualização automática.

#### O que roda sozinho, e como desligar

Em toda sessão, o Claude lê os nomes e as descrições dos agents e das skills, e os hooks rodam no seu computador. O `claude plugin details bigtech@petrinhu` mostra, na linha `Always-on`, quantos tokens (pedaços de texto, a unidade do seu uso) isso acrescenta. As ferramentas que vigiam a sua máquina ou trabalham sozinhas só começam quando você as liga.

Para desligar o plugin, rode `claude plugin disable bigtech@petrinhu`; se você instalou o pacote completo, desabilite antes o `bigtech-completo@petrinhu`. A tabela [O que roda sozinho](https://github.com/petrinhu/bigtech_plugin/wiki/Instalacao#o-que-roda-sozinho-o-que-custa-e-como-desligar) da wiki lista cada parte, o que custa, como desligá-la e como desinstalar.

#### Opcional: manter_ligado (só Linux com systemd)

`manter_ligado` mantém a conexão de dados viva com a tampa fechada e salva o estado das sessões com 5% de bateria, sem desligar a máquina. Depende do systemd e roda só em Linux com systemd.

#### Opcional: eficacia (só Linux com systemd)

O timer da `eficacia` confere as sessões a cada 5 minutos, sem usar modelo de IA. Ele exige Linux com `systemd --user`. Para ligá-lo, rode no terminal:

```
bash ~/.claude/plugins/cache/petrinhu/bigtech/<versão>/skills/eficacia/bin/vigia.sh instalar --intervalo 5
```

Troque `<versão>` pela versão que o `claude plugin list` mostra para o `bigtech@petrinhu`; o `claude plugin list --json` traz a pasta inteira no campo `installPath`. Ou peça `/bigtech:eficacia --gerente` numa sessão: ele confere o timer e oferece instalar.

Sem o timer, fica desligada a vigia, que avisa quando uma sessão empaca. A trava "líder dormindo" e a fila continuam funcionando, porque seguem o autopilot: o `/autopilot --sleep`, digitado por você numa sessão, liga a trava no projeto dessa sessão (o repositório git dela ou, fora do git, a pasta onde você o digitou) por até 10 horas, e o `/autopilot --wake` entrega os itens desse projeto que estão na fila. A cada atualização do plugin, rode o `instalar` de novo a partir da pasta da versão nova; para desligar o timer, rode `remover` no lugar dele.

### Uso

As instruções do usuário (o CLAUDE.md global e o do projeto, e as regras que eles referenciam) prevalecem sobre os manuais, agents e lembretes deste plugin em qualquer conflito. Onde divergirem, siga as do usuário.

As 4 skills de orquestração são os pontos de entrada: `/bigtech:bigtech`, `/bigtech:proj_software`, `/bigtech:proj_jogo` e `/bigtech:tab_pendencias`. Invoque por barra ou descreva a intenção em linguagem natural: o Claude escolhe a skill cuja descrição casa com o pedido e, em projeto ainda não classificado, o reforço de modo aponta os pedidos da constelação para o `/bigtech:bigtech`. As demais skills são atalhos de agent, um orquestrador de caso ou ferramentas operacionais, listadas em [Skills](#skills).

Digite sempre o prefixo `bigtech:`. Com ele, o comando chega à skill do plugin mesmo quando outra skill tem o mesmo nome; o nome sem o prefixo só funciona enquanto nenhuma outra skill ou comando o usa.

#### `/bigtech:bigtech`: montar a constelação

Camada de negócio e liderança (produto, marketing, vendas, jurídico, finanças, release). Invoca o Chief of Staff (Cósimo), que classifica o porte, recomenda a variante de pipeline (o usuário confirma) e devolve o mapa de ativação: quais C-levels e operacionais ligar, em quais das 12 fases.

```
/bigtech:bigtech ./meu-projeto
/bigtech:bigtech "app de agenda para clínicas" --porte early --dispatch
```

Use quando quiser "montar o time", "organizar como bigtech", "qual pipeline e quais agents", "quem lidera isso" ou "classificar o porte".

#### `/bigtech:proj_software`: motor de SDLC

Orquestra o ciclo de vida de software em 5 macrofases, alocando os agents de engenharia por nível, com gatekeeper anti-over-engineering e segurança transversal (shift-left). É para onde o `/bigtech:bigtech` delega a execução de engenharia.

```
/bigtech:proj_software
/bigtech:proj_software "API de pagamentos com idempotência"
```

Use quando começar um projeto novo de software: "vou criar um software", "novo sistema", "construir feature", "qual fluxo seguir".

#### `/bigtech:proj_jogo`: motor de desenvolvimento de jogo

O par do `/bigtech:proj_software` para jogos: toca o ciclo de desenvolvimento de jogo em 5 macrofases com o time de game, com gatekeeper anti-over-engineering calibrado de game jam a AAA.

```
/bigtech:proj_jogo
/bigtech:proj_jogo "jogo de plataforma 2D para uma game jam de 48 horas"
```

Use quando o projeto for um jogo: "vou fazer um jogo", "novo jogo", "game design", "game jam".

#### `/bigtech:tab_pendencias`: tabela de planejamento WSJF

Cria e mantém uma tabela de pendências ordenada de cima para baixo na sequência que minimiza retrabalho, combinando ordenação topológica (dependência) com WSJF (valor). A coluna "Onda" marca passos de igual valor que rodam em paralelo.

```
/bigtech:tab_pendencias --create
/bigtech:tab_pendencias --show
/bigtech:tab_pendencias --reorder
```

Use para planejar passos, ordenar backlog, ou perguntar "o que falta" e "em que ordem fazer".

**Manter a tabela fresca.** Marcar status é barato e manual; reordenar é caro e raro. Ao commitar trabalho que fecha ou avança um item do `TODO.md`, cite o ID do item na mensagem do commit e toque a coluna `Status` no mesmo commit (implementação entregue → `🔍 Pendente verificação`; `✅` quando o CI do ramo fecha verde). Reordenar, por outro lado, só roda pelo `--reorder`, e só quando um input de priorização muda e você decide reordenar. Veja [docs/tabela-pendencias-frescor.md](docs/tabela-pendencias-frescor.md).

### Skills

Cada skill é invocada com o prefixo do plugin, como `/bigtech:<skill>`.

| Skill | Tipo | Função |
|---|---|---|
| `bigtech` | orquestração | Monta a constelação e classifica o porte do projeto. |
| `proj_software` | orquestração | Toca o ciclo de vida de software (SDLC) em 5 macrofases. |
| `proj_jogo` | orquestração | Toca o desenvolvimento de jogo com o time de game, de game jam a AAA. |
| `tab_pendencias` | orquestração | Cria e ordena a tabela de backlog WSJF (`TODO.md`). |
| `visual-design-director` | atalho de agent | Design visual de alta fidelidade, renderizado e conferido na tela. |
| `dr-advogado` | atalho de agent | Trabalho jurídico brasileiro: análise de processo, pesquisa com fonte, peças. |
| `dr-medico-perito` | atalho de agent | Perícia médica: laudos, nexo causal, dano e incapacidade. |
| `dr-medico-psiquiatra` | atalho de agent | Psiquiatria forense: imputabilidade, capacidade civil, dano psíquico. |
| `dr-medico-trabalho` | atalho de agent | Medicina do trabalho: nexo ocupacional, insalubridade, periculosidade. |
| `pericia-medica` | orquestrador de caso | Conduz um caso médico-jurídico com o quarteto de agents médicos e jurídico. |
| `learning-designer` | atalho de agent | Design instrucional: aulas, atividades, quizzes e planos de curso. |
| `suporte-linux` | atalho de agent | Suporte Linux interativo: detecta a distro primeiro e pergunta antes de cada comando. |
| `watchcode` | operacional | Vigia o journal e os coredumps durante o trabalho dos agents e captura crashes reais. |
| `autopilot` | operacional | Chave exclusiva do líder para o trabalho autônomo no projeto atual (`--on`, `--sleep`, `--wake` ou o alias `--awake`, `--yolo`, `--off`, `--status`); roda só quando o líder digita o comando. |
| `manter_ligado` | operacional | Mantém a conexão com a tampa fechada e salva as sessões com 5% de bateria (só Linux com systemd). |
| `eficacia` | operacional | Mais trabalho útil pelo menor gasto: um timer do sistema, sem modelo, vigia as sessões, e a sessão de gerência ou de projeto enfileira a pergunta ao líder em vez de bloquear, e um monitor de agents dentro da sessão (`--sessao`) (o timer exige systemd --user). |

Atalhos como `/bigtech:dr-advogado` e `/bigtech:learning-designer` chamam o agent de mesmo nome, que também leva o prefixo `bigtech:` (por exemplo, o agent `bigtech:dr-advogado`).

### Comandos e parâmetros

Digite todo comando com o prefixo do plugin, como `/bigtech:<skill>`. O que está entre colchetes é opcional, e `a|b` quer dizer um dos valores. Seis comandos só rodam quando você os digita, e o Claude nunca os inicia sozinho: `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`, `learning-designer` e `autopilot`. Os outros dez também começam por um pedido em palavras que case com a descrição deles. A página [Comandos](https://github.com/petrinhu/bigtech_plugin/wiki/Comandos) da wiki traz exemplos de cada comando.

| Comando | Parâmetros | O que os parâmetros fazem |
|---|---|---|
| `/bigtech:bigtech` | `[caminho ou descrição]` `[--porte early\|scale\|bigtech]` `[--dispatch]` | O caminho ou a descrição indica o projeto a classificar. O `--porte` dá ao Cósimo uma dica de porte, que ele confere com os sinais do projeto; o valor antigo `solo` vale como `early`, com um aviso. O `--dispatch` despacha os C-levels do mapa de ativação sem esperar a sua aprovação. |
| `/bigtech:proj_software` | `[texto livre]` | Sem flags. O texto diz que software ou feature construir. |
| `/bigtech:proj_jogo` | `[texto livre]` | Sem flags. O texto diz que jogo fazer. |
| `/bigtech:tab_pendencias` | `--create`, `--show`, `--main`, `--reorder`, `--add`, `--drain`, `--audit`, `--fix` ou `--add_tests_audit` | O `--create` monta o `TODO.md` na ordem que minimiza retrabalho. O `--show` mostra a tabela inteira, com os itens feitos, e o `--main` só o que falta. O `--reorder` reordena a tabela e drena a seção INBOX. O `--add` traz um item novo pelo fluxo de entrada, e o `--drain` trata a sobra da seção INBOX. O `--audit` confere a estrutura do `TODO.md` e só lê. O `--fix` aplica duas correções mecânicas, primeiro como simulação e depois cada classe só com o seu sim. O `--add_tests_audit` acrescenta os itens de teste e de auditoria que você escolher no catálogo. Sem opção, a skill traduz as suas palavras, como "o que falta", numa opção. |
| `/bigtech:visual-design-director` | `[pedido ou produto]` `[--modo redesign\|greenfield]` `[--escopo tela\|fluxo\|produto]` `[--stack web\|qt\|desktop]` | O `--modo redesign` é para um produto que já existe, e o `--modo greenfield` para um que ainda está no planejamento. O `--escopo` dá o tamanho do trabalho: uma tela, um fluxo ou o produto inteiro. O `--stack` dá a tecnologia alvo. |
| `/bigtech:dr-advogado` | `[pedido]` `[--resumir]` `[--tarefa resumo\|analise\|peca\|pesquisa\|tese\|parecer\|prazo]` `[--area civil\|penal\|trabalhista\|tributario\|...]` `[--arquivo caminho/dos/autos.pdf]` | O `--resumir` dá só um resumo em linguagem simples, sem parecer, análise, tese ou peça. O `--tarefa` diz o tipo de trabalho: resumo, análise, peça, pesquisa, tese, parecer ou prazo. O `--area` diz a área do direito; a lista é aberta. O `--arquivo` indica o arquivo a ler. |
| `/bigtech:dr-medico-perito` | `[pedido]` `[--resumir]` `[--tarefa parecer\|analise-laudo\|quesitos\|nexo\|dano\|impugnacao\|pesquisa]` `[--area previdenciaria\|erro-medico\|trabalhista\|psiquiatrica\|legal\|dpvat\|...]` `[--arquivo caminho/do/laudo.pdf]` | O `--resumir` descreve o documento em linguagem simples, sem parecer, nexo, graduação ou crítica. O `--tarefa` diz o tipo de trabalho: parecer, análise de laudo, quesitos, nexo causal, dano, impugnação ou pesquisa. O `--area` diz a área pericial; a lista é aberta. O `--arquivo` indica o arquivo a ler. |
| `/bigtech:dr-medico-psiquiatra` | `[pedido]` `[--resumir]` `[--tarefa imputabilidade\|capacidade-civil\|incapacidade-psiquica\|dano-psiquico\|burnout\|eem\|laudo\|quesitos\|impugnacao]` `[--arquivo caminho/dos/autos.pdf]` | O `--resumir` descreve o documento em linguagem simples, sem parecer, diagnóstico, nexo ou conduta. O `--tarefa` diz o tipo de trabalho: imputabilidade, capacidade civil, incapacidade psíquica, dano psíquico, burnout, exame do estado mental (`eem`), laudo, quesitos ou impugnação. O `--arquivo` indica o arquivo a ler. Não há `--area`. |
| `/bigtech:dr-medico-trabalho` | `[pedido]` `[--resumir]` `[--tarefa nexo\|insalubridade\|periculosidade\|ler-dort\|documento\|quesitos\|impugnacao\|conformidade]` `[--arquivo caminho/do/ltcat.pdf]` | O `--resumir` descreve o documento em linguagem simples, sem parecer, nexo, classificação ou crítica. O `--tarefa` diz o tipo de trabalho: nexo ocupacional, insalubridade, periculosidade, LER/DORT, documento, quesitos, impugnação ou conformidade. O `--arquivo` indica o arquivo a ler, como um LTCAT. Não há `--area`. |
| `/bigtech:pericia-medica` | `[caso ou objetivo]` `[--med_only]` `[--objetivo impugnar-laudo\|erro-medico-autor\|defesa-medico\|formular-quesitos\|viabilidade\|doenca-ocupacional\|insalubridade\|acidente-trabalho\|ler-dort\|imputabilidade\|capacidade-civil\|incapacidade-psiquica\|dano-psiquico\|burnout]` `[--arquivo caminho/dos/autos.pdf]` | O `--med_only` entrega só a perícia médica e oferece o advogado no fim, como passo opcional. O `--objetivo` diz o objetivo do caso, que, com a natureza do caso, decide quais médicos entram. O `--arquivo` indica o arquivo a ler. |
| `/bigtech:learning-designer` | `[tema ou pedido]` `[--faixa crianca\|adolescente\|adulto]` `[--tempo 50min\|3h\|8sem]` `[--formato plano\|sequencia\|atividade\|avaliacao\|roteiro\|relampago\|curriculo]` | O `--faixa` diz o público: criança, adolescente ou adulto. O `--tempo` diz a duração, na forma `--tempo 50min\|3h\|8sem` (semanas). O `--formato` diz a entrega: plano de aula, sequência didática, atividade, avaliação com rubrica, roteiro de condução, aula relâmpago ou currículo completo. |
| `/bigtech:suporte-linux` | `[texto livre]` | Sem flags. O texto descreve o problema. |
| `/bigtech:watchcode` | `--on`, `--off`, `--status`, `pin` ou `unpin` | O `--on` começa a vigiar o journal e os coredumps. Enquanto nada é achado, a vigia não faz nenhuma chamada ao modelo; um achado chega à sessão no próximo evento de pedido (um prompt que você digita, ou o retorno de um agent ou de uma tarefa em segundo plano) ou no fim do turno, e por isso uma sessão parada só o vê nessa hora. A vigia dura até o `--off` ou o fim da sessão; o `/clear` e a troca pelo `/resume` também a encerram, com um aviso. O `--off` mostra o resumo e desliga o daemon quando nenhuma outra sessão o usa. O `--status` mostra se a vigia está viva, com o resumo até ali e `[PINADO]` quando o daemon está fixado. O `pin` mantém o daemon no ar mesmo sem sessão usando, e o que ele achar nesse tempo vem no próximo `--on`; o `unpin` desfaz isso. Se a vigia não começa, ou se a sessão ainda não carregou o hook de entrega, o `--on` responde `NÃO ARMOU`, com o motivo; o `pin` faz o mesmo quando o daemon não sobe. As formas antigas `on`, `off` e `status` também valem; `pin` e `unpin` não têm forma com `--`. |
| `/bigtech:autopilot` | `[--on\|--sleep\|--wake\|--awake\|--yolo\|--off\|--status]` | Também se digita `/autopilot`. Uma ou mais opções numa ordem só, ou nenhuma, para ver o estado. Detalhes na subseção seguinte. |
| `/bigtech:manter_ligado` | `--on`, `--off`, `--status` ou `--limpar`; sem opção, vale `--status` | O `--on` registra a sessão e liga um guardião que impede a suspensão com a tampa fechada, avisa com 20% de bateria e salva todas as sessões registradas com 5%, sem desligar a máquina. Se o guardião não sobe, a resposta é `NÃO ARMOU`, com o motivo. O `--off` tira o registro da sessão; o guardião só cai com o último `--off`. O `--status` mostra se está armado. Quando não dá para ler a bateria, o `--on` e o `--status` armado avisam que o alerta e o salvamento não vão acontecer. O `--limpar` apaga os snapshots salvos, depois de perguntar a você. As formas antigas sem `--` também valem. Com `MEMO_HEADLESS=1` no ambiente ao rodar o `--on` (desligado por padrão), com 5% ele também roda `claude -p` com a skill opcional `/memo_persistente`, que não faz parte do plugin. Só Linux com systemd --user. |
| `/bigtech:eficacia` | `--gerente`, `--projeto`, `--sessao`, `--sessao --off`, `--sessao --status`, `--status` ou `--agents [N]`; sem opção, vale `--status` | O `--gerente` faz desta sessão a gerente das outras, confere o timer da vigia e oferece instalá-lo. O `--projeto` faz a sessão do projeto se gerenciar: junta as perguntas que prevê antes de você sair e depois segue. O `--sessao` liga um monitor dos agentes dentro desta sessão, com uma passada a cada 5 minutos por até 7 dias, que morre com a sessão; o `--sessao --off` o desliga e o `--sessao --status` o mostra. O `--sessao --tick` é a passada que o próprio ciclo envia, não um comando para digitar. O `--status` mostra a disponibilidade e o tempo de espera de cada sessão nas últimas 24 h. O `--agents N`, com N de 0 a 10, define um mínimo de agentes trabalhando ao mesmo tempo, só para esta sessão. Vem desligado, o `0` o desliga, e ele só vale quando você o digita como o prompt inteiro. Abaixo do mínimo, o turno que termina volta, pedindo ao Claude que lance agentes para trabalho que de fato exista ou que dê um motivo: uma vez por prompt que você digita, e de novo a cada vez que a contagem de agentes chega ao mínimo e cai. Um pedido disparado por timer não conta como digitado. O `--agents` sem número mostra o mínimo e os últimos desfechos, e o `--agentes` é um alias. A página [eficacia](https://github.com/petrinhu/bigtech_plugin/wiki/Skill-eficacia) da wiki traz o detalhe. As formas antigas `gerente`, `projeto` e `status` também valem. O sono que enfileira as perguntas vem do `/bigtech:autopilot --sleep`. |

A skill `eficacia` traz também um script de terminal, sem modelo, o `vigia.sh`; os subcomandos dele estão na página da wiki.

#### `/bigtech:autopilot`: trabalho autônomo no projeto atual

Uma chave de trabalho autônomo que só você liga, digitando o comando. Enquanto ela vale, as escolhas reversíveis dentro do escopo pedido deixam de vir a você: o C-level do tema decide cada uma depois de pesquisar, e a sessão a anota no log de decisões do projeto antes de agir. Todo o resto continua vindo a você, por pergunta ou, enquanto o projeto dorme, pela fila. Funciona em qualquer pasta, com ou sem git, só no Linux (WSL incluído) e no macOS, menos as pastas que ele recusa fora do git (`ROOT_NOT_ALLOWED`), como `/`, `HOME`, a pasta de config e `/etc`; veja **Onde vale**.

```
/bigtech:autopilot --on
/bigtech:autopilot --sleep
/bigtech:autopilot --wake
/bigtech:autopilot --status
/bigtech:autopilot --off
```

| Opção | O que faz |
|---|---|
| `--on` | Liga sem prazo, até o `--off`. Grava os quatro escopos padrão: `push` (publicar commits em qualquer branch, a padrão incluída, sem push forçado, apagar ref, mirror ou prune), `merge` (merge numa branch que não seja a padrão), `tag` (criar e publicar uma tag nova ou uma release, nunca mover nem apagar uma publicada) e `clean` (só as remoções que um utilitário de limpeza de fora do plugin, `$HOME/.claude/hooks/autonomo_clean.py`, aceita; sem ele, o `clean` não libera nada). Numa pasta sem git, só vale o `clean`. A partir do yolo, encerra na hora a janela do yolo. A partir do sono, acorda o projeto: como no `--wake`, a nota diz `Fila devida`, e a fila que esperava é entregue na hora. |
| `--sleep` | O projeto dorme por 10 h: a sessão não para para perguntar. As perguntas e os pedidos de permissão vão para a fila, e ela passa a um trabalho que não dependa deles. Depois de 10 h, a bandeira volta a valer como on, e a fila espera o `--wake`. Digitar de novo reinicia as 10 h. A partir do yolo, encerra o yolo e começa o sono. Os escopos ficam como estavam. |
| `--wake`, `--awake` | Volta ao on se o projeto dormia, mesmo depois de vencidas as 10 h. Só então a fila fica devida: a nota acrescenta `Fila devida: a sessão acordou; entregue a fila do eficacia antes de seguir (seção 2).`, e a skill entrega a fila, primeiro os itens deste projeto, depois os itens sem projeto. As perguntas chegam a você em lotes de até 4, com a opção recomendada primeiro, e a skill lista as decisões ainda marcadas `a ratificar` no log de decisões. Os itens de outros projetos ficam na fila. Sem sono para encerrar, a nota diz `Resultado: sem mudança.`, e nada é entregue. |
| `--yolo` | Por 8 h, a bandeira grava oito classes irreversíveis e libera seis: `force-push` (qualquer branch, a padrão incluída, e apagá-la), `history-rewrite` (reescrever commits publicados, e mover ou apagar uma tag publicada, o que também pede `tag`), `data-delete` (dados que não se regeneram, `gh repo delete` incluído), `deploy-irreversible` (mudança em produção sem volta), `merge-main` (merge na branch padrão) e `install` (instalar, remover ou atualizar software ou modelo). `legal` (atos com efeito jurídico em seu nome) e `secret-key` (credenciais) ficam com você em qualquer nível. Em cada ação, o C-level do tema decide depois de pesquisar e anota a decisão, com o plano de reversão, no log de decisões antes de agir, e um agente especialista a executa. É recusado enquanto o projeto dorme; `--wake --yolo` funciona. A recusa (`YOLO_EM_SONO`) vale mesmo depois de vencidas as 10 h do sono, quando o banner e o `--status` já mostram on, porque o hook de prompt decide pelo estado gravado, que mantém o sono até um `--wake` ou um `--on`. Digitar de novo reinicia as 8 h. Depois de 8 h, a bandeira volta a valer como on. Fora do git, saem `force-push`, `history-rewrite` e `merge-main`. |
| `--off` | Apaga a bandeira, e a sessão volta às suas regras normais. É uma ordem como as outras: você precisa digitá-la, e ela passa pela mesma conferência de origem. Se for recusada, rode num terminal fora do Claude Code `python3 "$HOME/.claude/hooks/autonomo_mode.py" off --projeto "<raiz principal>"`, que apaga só as bandeiras deste projeto, ou `python3 "$HOME/.claude/hooks/autonomo_mode.py" off --tudo`, que apaga todas as bandeiras e todos os tokens de limpeza de uso único. Essa ferramenta fica fora do plugin; sem ela, apague o arquivo da bandeira nesse terminal, e o `--status` mostra o nome dele. |
| `--status`, ou sem opção | Mostra o estado e não grava nada: o nível, o sono, os escopos, no yolo as seis classes abertas, a idade da bandeira, o fim de cada janela na hora local, o número de itens na fila, contado para a máquina inteira, e as decisões ainda marcadas `a ratificar`. O `--status` só vale sozinho. |

> **Aviso sobre o `--yolo`, nas palavras do autor:** "o modo yolo existe por questões de liberdade mas é um modo altamente NÃO recomendado para uso e você ao usar fará sob sua conta e risco!" Por 8 horas, a sessão para de perguntar antes das seis classes, e só as suas regras de permissão ficam entre ela e essas ações.

**Nunca, em nenhum nível.** Gasto, ou seja, toda ferramenta MCP fora de uma lista fechada de ferramentas gratuitas de leitura, e comandos perigosos, como `sudo`, `su`, `mkfs`, `wipefs`, `dd` em `/dev/`, `shutdown`, escrita em `/etc` ou `/boot`, ou a remoção recursiva de `/`, de `HOME` ou da pasta de config. A bandeira não concede nenhum dos dois; a guarda do plugin não aplica esta lista desde 26/12/2026.

**Opções combinadas.** Várias opções vão numa ordem só, cada uma depois de um espaço. O `--off` com qualquer outra opção vale como `--off`, menos com o `--status`, que só vale sozinho (`ORDEM_INVALIDA`). O `--sleep` com o `--yolo`, ou com o `--wake`, é recusado. As demais se aplicam na ordem `--on`, `--wake`, `--sleep`, `--yolo`, e um passo recusado recusa a ordem inteira. Assim, `--wake --yolo` acorda o projeto e depois liga o yolo. O `--wake --off` apaga a bandeira e deixa a fila no arquivo dela: a sessão só a entrega se você pedir.

**Só vale o comando digitado.** O comando abre o prompt, no primeiro caractere, como `/bigtech:autopilot` ou `/autopilot`, seguido só das opções, cada uma depois de um espaço, numa linha só, sem nada depois. Prefira o prefixo: a forma curta só chega a esta skill enquanto nenhuma outra usa o nome. Um pedido em palavras, um prompt agendado ou em laço, uma notificação de tarefa, um evento de canal, o relatório de um subagente ou a mensagem de outra sessão nunca mudam a bandeira, e o Claude nunca roda o comando sozinho. Toda ordem que muda a bandeira, `--off` incluído, passa também por uma conferência de origem antes que o hook de prompt do plugin grave algo: a sessão precisa ser interativa, não um `claude -p`, e a guarda de agenda do plugin precisa estar registrada. Essa conferência é um esforço de defesa, não uma prova. Medição feita só de dentro do shell de um agente: 3 de 3 recusas (ORIGEM_NAO_HUMANA); ainda não repetida num terminal fora de agente. É proteção de melhor esforço, não prova. Enquanto um teste medido não mostrar que uma ordem enviada por `claude -p` é recusada, um agente que tenha shell pode obter o autopilot do projeto, yolo incluído. Uma ordem recusada não grava nem apaga nada, e a nota do hook traz um código, como `ORDEM_INVALIDA` ou `YOLO_EM_SONO`. A página da wiki lista todos os códigos, `FALHA_IO` incluído, que marca uma chamada de sistema que falhou, e não uma recusa.

**Banner.** Enquanto uma bandeira vale para o projeto, o hook de prompt do plugin acrescenta à sessão uma linha a cada prompt seu, como `Autopilot ligado há 5h. nível on. Regras: <caminho>`. Dormindo, a linha traz também `dormindo até 03:40`; no yolo, `nível yolo até 22:40`. No teste ao vivo de 19/12/2026, a linha apareceu na tela em 3 de 3 prompts. O `--status` é a forma direta de ler o estado.

**Arquivos.** A bandeira é um arquivo por projeto, `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/<slug>.json`, numa pasta com modo `0700` e com o arquivo em modo `0600`, e não sai da sua máquina. O slug é o nome da pasta, com os caracteres incomuns trocados por `-` e cortado em 48 caracteres, mais um hífen e 8 dígitos hexadecimais de um hash do caminho do projeto, como `proj-277ae841`; a página da wiki traz a regra completa. A bandeira não tem prazo de idade, e as atualizações do plugin a mantêm. Desabilitar o plugin a suspende, e habilitá-lo de novo a revive (caso ainda não testado ao vivo). As decisões vão para o log de decisões do próprio projeto, como `docs/decisoes.md` ou `decisions.md`; sem nenhum, a primeira decisão cria `docs/decisoes_autopilot.md`. O log só cresce: uma entrada nunca é editada, e uma ratificação ou correção é uma entrada nova. A fila é um arquivo só para a máquina inteira, `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/fila.md`, com a raiz do projeto em cada item.

**Onde vale.** Num repositório git, a bandeira cobre o worktree principal, os worktrees ligados e as subpastas, mas não um repositório aninhado, o repositório de fora nem um submódulo; repositório bare e git dir separado não são suportados. Fora do git, cobre a pasta onde você digitou a ordem e as subpastas fora de qualquer repositório. Ali só vale o `clean`, e o yolo perde `force-push`, `history-rewrite` e `merge-main`. Fora do git, a ordem é recusada (`ROOT_NOT_ALLOWED`) em `/`, em `HOME` e nos ancestrais dele, dentro da pasta de config e em pastas do sistema ou compartilhadas fora de `HOME`, como `/etc`, `/usr`, `/var`, `/tmp` e `/opt`. Se você criar um repositório depois numa pasta com bandeira, digite `--on` de novo na raiz dele para ganhar os escopos git. No Windows, nativo ou por Cygwin ou MSYS, toda ordem é recusada com `Autopilot não suportado nesta plataforma; nada foi gravado.`

**O que protege você.** A bandeira não concede permissão sozinha. Sem gates que a leiam, toda ação que pede a sua permissão continua pedindo, e muda só como a sessão decide; enquanto o projeto dorme, esses pedidos são negados e vão para a fila, em vez de aparecer. O plugin não traz esses gates. Nenhuma bandeira levanta uma regra de negação das suas configurações. Uma guarda do plugin, `hooks/autopilot_guarda.py`, roda antes de cada chamada de ferramenta e só nega, com ou sem bandeira, três coisas: a escrita na pasta de bandeiras; levar a ordem `/autopilot` a outra execução (ferramenta de agenda ou mensagem, `claude -p` ou digitação em terminal); e rodar o escritor da bandeira por Bash. Não nega gasto nem comandos perigosos. A análise dela é estática e tem limites declarados, listados na seção Security da entrada 2.5.0 do [CHANGELOG.md](./CHANGELOG.md). Os dois hooks do autopilot têm tempo limite: 30 s para o hook de prompt, `hooks/autopilot_cmd.py`, e 10 s para a guarda. Se a guarda passa do limite dela ou não consegue iniciar, o Claude Code deixa a chamada seguir; veja o [SECURITY.md](./SECURITY.md).

### Agents

#### C-level (12)

| Agent | Cargo | Domínio |
|---|---|---|
| `celso-ceo` | CEO | Estratégia e arbitragem |
| `capitolino-cpo` | CPO | Produto e design |
| `caetano-cto` | CTO | Engenharia do produto |
| `camilo-cmo` | CMO | Marketing e go-to-market |
| `cosmo-coo` | COO | Execução cross-funcional |
| `narciso-ciso` | CISO | Segurança |
| `candido-cdo` | CDO | Dados, analytics e ML |
| `caio-caio` | CAIO | IA como capability |
| `confucio-cfo` | CFO | Finanças e orçamento |
| `cicero-cro` | CRO | Receita e vendas |
| `claudio-clo` | CLO | Jurídico (general counsel) |
| `cosimo-chief-of-staff` | Chief of Staff | Roteamento de pipeline, anti-over-engineering |

#### Operacionais (59)

**Engenharia (15):** `software-architect`, `tech-lead`, `backend-engineer`, `frontend-engineer`, `mobile-engineer`, `embedded-firmware-engineer`, `hardware-engineer`, `linux-diag`, `devops-sre`, `performance-engineer`, `network-engineer`, `network-security-engineer`, `security-engineer`, `qa-engineer`, `release-manager`.

**Dados e IA (4):** `data-engineer`, `data-scientist`, `ml-engineer`, `applied-ai-engineer`.

**Produto, UX e Design (8):** `product-manager`, `business-analyst`, `ux-researcher`, `ux-ui-designer`, `visual-design-director`, `ux-writer`, `accessibility-specialist`, `art-director`.

**Gestão e Pessoas (3):** `engineering-manager`, `scrum-master`, `engineering-coach`.

**Marketing, Crescimento e Receita (7):** `content-seo`, `pr-comms`, `growth-engineer`, `community-manager`, `customer-success`, `revenue-ops`, `product-marketing-manager`.

**Suporte, Docs, Legal, Educação e i18n (7):** `support-engineer`, `technical-writer`, `compliance-legal`, `internal-auditor`, `i18n-l10n-specialist`, `revisor-textual`, `learning-designer`.

**Desenvolvimento de jogos (11):** `game-producer`, `lead-game-designer`, `economy-designer`, `level-designer`, `narrative-designer`, `narrative-writer`, `gameplay-engineer`, `engine-graphics-programmer`, `game-animator`, `3d-artist-rigger`, `audio-designer-composer`.

**Perícia médica e jurídico (4):** `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`.

Ao serem acionados, 63 dos 71 agents fazem um pre-flight da tabela de pendências (`TODO.md` na raiz): os 12 C-level a exigem como pré-condição no mapa de ativação; 51 operacionais sinalizam caso falte e seguem com a tarefa. Os outros 8 não fazem essa checagem: `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`, `learning-designer`, `linux-diag`, `narrative-writer` e `revisor-textual`.

### Hooks

| Hook | Evento | Função |
|---|---|---|
| `tdd_guard.py` | PreToolUse (Write\|Edit) | Guard-rail de TDD: bloqueia código fora do ciclo red, green, refactor. Opt-in por projeto. |
| `tdd_runner.py` | PostToolUse (Write\|Edit) | Roda a suíte de testes após a edição e reporta o resultado ao ciclo TDD. |
| `bigtech_session_init.py` | SessionStart | Injeta o caminho dos manuais no contexto (docs-bootstrap), avisa se o `caveman` está ativo e avisa das dependências recomendadas que faltam. |
| `bigtech_porte_reminder.py` | SessionStart | Com o marcador `.bigtech-porte` na raiz do projeto, ancora o modo de operação bigtech no início da sessão e cita o porte registrado. Sem o marcador, em projeto de código (com arquivo de build ou manifesto, como `package.json` ou `pyproject.toml`), lembra de classificar o porte com `/bigtech:bigtech`. Fora disso, fica em silêncio. |
| `tab_pendencias_reminder.py` | SessionStart, UserPromptSubmit | Lembrete de tempo de sessão da tabela de pendências. No SessionStart, registra a hora de início da sessão; no UserPromptSubmit, uma vez por sessão, se o projeto tem o marcador `.bigtech-porte` e um `TODO.md` e a sessão já passou de 2 horas, lembra de marcar no `Status` os itens entregues e de reordenar pelo `/bigtech:tab_pendencias --reorder` só quando a prioridade mudar. O limite de tempo, ou o desligamento do lembrete, fica num `.tab-staleness.json` opcional na raiz do projeto. Só lembra, nunca bloqueia nem reordena. |
| `skills/tab_pendencias/tools/hooks/tab_pendencias_reminder.py` | SessionStart, UserPromptSubmit | Sinais de frescor da tabela de pendências, da skill `tab_pendencias`. No SessionStart: repositório `git` sem `TODO.md` (sugere `/bigtech:tab_pendencias --create`), tabela com itens pendentes ou em andamento sem toque há vários commits ou dias (medido com `git` só para leitura), INBOX que precisa de triagem, itens acumulados à espera de verificação, decisões à sua espera que envelheceram e entradas inacabadas no journal de intake. No UserPromptSubmit: notas novas em `inbox/`, escritas por outra sessão. Os limiares ficam na seção `[signals]` de um `.tab_pendencias.ini` opcional ao lado do `TODO.md`. Só lembra, nunca bloqueia nem reordena. |
| `bigtech_reinforce.py` | UserPromptSubmit | Reforça o modo bigtech e roteia ativação por linguagem natural para `/bigtech:bigtech`. Escopado por marcador, anti-ruído. |
| `skills/eficacia/bin/hook_lider_dormindo.sh` | PreToolUse (AskUserQuestion) | Da skill `eficacia`. Enquanto o projeto da sessão dorme pelo autopilot (`/autopilot --sleep`), nega a pergunta, grava-a com as opções e a raiz do projeto numa fila local e manda o agente levar a dúvida técnica ao C-level do domínio ou trocar de trabalho. Fora disso, ou se a leitura da bandeira do autopilot falhar, sai em silêncio. |
| `skills/eficacia/bin/hook_permissao.sh` | PermissionRequest | Da skill `eficacia`. Enquanto o projeto da sessão dorme, nega o pedido de permissão, grava na mesma fila a ferramenta e um resumo curto (o programa e o subcomando de um comando, ou o caminho de um arquivo) e manda o agente trocar de trabalho. Fora disso, ou se a leitura da bandeira do autopilot falhar, sai em silêncio e o pedido chega a você como sempre. |
| `skills/eficacia/bin/hook_fim_turno.sh` | Stop | Da skill `eficacia`. Enquanto o projeto da sessão dorme, bloqueia uma vez o fim do turno e aponta um item do `TODO.md` que não dependa da resposta pendente ou, se a escolha for reversível, a opção recomendada num ramo próprio, sem merge; se nada sobrar, o agente pode parar. A tentativa seguinte de parar passa (`stop_hook_active`), sem laço. Ele também chama o `hooks/agentes_minimo.py`: numa sessão em que você digitou `/bigtech:eficacia --agents N`, o turno que termina abaixo desse mínimo de agentes volta uma vez por prompt que você digita, e de novo a cada vez que a contagem chega ao mínimo e cai. O fim de turno seguinte registra o desfecho; a resposta que já traz o motivo é só registrada. Por último, onde o `watchcode` está ligado, ele chama o `hooks/watchcode_entrega.py`: um achado ainda não entregue também bloqueia o fim do turno, para a sessão o ver. A resposta é sempre uma decisão só. Sem o sono, sem mínimo e sem achado, sai em silêncio; uma falha na leitura da bandeira do autopilot conta como acordado. |
| `hooks/autopilot_cmd.py` | UserPromptSubmit | Hook de prompt do autopilot e único escritor da bandeira do autopilot. Aplica a ordem `/autopilot` digitada pelo líder (`--on`, `--sleep`, `--wake` ou o alias `--awake`, `--yolo`, `--off`, `--status`) e anota o desfecho no contexto. Com bandeira cobrindo o projeto, põe o banner do autopilot em todo prompt. Sem bandeira e sem ordem, fica em silêncio. |
| `hooks/autopilot_guarda.py` | PreToolUse (todas as ferramentas) | Guarda do autopilot. Só nega, nunca concede, com ou sem bandeira: escrita na pasta de bandeiras; a ordem `/autopilot` levada a ferramenta de agenda, mensagem ou terminal, a um comando de agenda como o `crontab` ou a outro `claude`; e o escritor da bandeira rodado por Bash. Os limites estão no [SECURITY.md](SECURITY.md). |
| `hooks/agentes_minimo.py` | UserPromptSubmit, PreToolUse (todas as ferramentas) | Da skill `eficacia`: o mínimo de agentes por sessão. No prompt, grava o `/bigtech:eficacia --agents N` digitado por você, depois da mesma prova de origem do autopilot, e rearma a cobrança a cada prompt que você digita. O hook de Stop acima o chama para a cobrança em si, sem entrada própria; um turno que termina no mínimo ou acima dele também rearma a cobrança. Antes de cada chamada de ferramenta, só nega, nunca concede: escrita na pasta de estado dele, o próprio script rodado por Bash e a ordem levada a ferramenta de agenda, mensagem ou terminal, a um comando de agenda como o `crontab` ou a outro `claude`. Sem a ordem na sessão, as partes de prompt e de Stop ficam em silêncio. |
| `hooks/watchcode_entrega.py` | UserPromptSubmit | Da skill `watchcode`, só no Linux. Numa sessão com a vigia ligada, entrega os crashes que o daemon achou, os vermelhos primeiro, e diz quando a vigia parou. O hook de Stop acima também o chama, sem entrada própria. Sem a vigia, deixa uma pequena marca, que o `--on` confere, e fica em silêncio: um processo de uns 15 ms por evento de pedido, em paralelo com os outros hooks, e nenhum token. |
| `skills/watchcode/bin/hook_fim_sessao.sh` | SessionEnd | Da skill `watchcode`, só no Linux. Quando uma sessão termina, apaga os arquivos que o `watchcode` guardou para ela. Se a vigia estava ligada, também desliga o daemon, a menos que outra sessão o use ou que ele esteja fixado, e no `/clear` e na troca pelo `/resume` avisa você de que a vigia acabou. Com a vigia desligada, trabalha em silêncio. |

O plugin declara 18 entradas de hook em 7 eventos (SessionStart, UserPromptSubmit, PreToolUse, PermissionRequest, Stop, PostToolUse e SessionEnd), servidas por 15 scripts (11 em Python e 4 em bash); o smoke test confere cada uma. O sono é de um projeto, não do seu usuário: os três hooks da `eficacia` só agem nas sessões que trabalham nesse projeto, ou seja, num repositório git e nos worktrees ligados a ele ou, fora do git, na pasta onde você digitou a ordem e nas subpastas dela fora de qualquer repositório. A fila que eles gravam é um arquivo só para a máquina inteira, com a raiz do projeto em cada pergunta e pedido de permissão. Já o mínimo de agentes e a vigia do `watchcode` são de uma sessão: cada um só age na sessão em que você o ligou.

### Compatibilidade

**Plataforma.** Funciona em Linux, macOS e Windows (nativo ou WSL), mas a skill `autopilot` só roda no Linux (WSL incluído) e no macOS: no Windows, nativo ou por Cygwin ou MSYS, ela recusa toda ordem e não grava nada. O mínimo de agentes da skill `eficacia` (`--agents N`) também só funciona no Linux e no macOS; no Windows, a ordem não grava nada. Os hooks de governança e TDD são Python puro e rodam de forma cross-platform; o pré-requisito rígido no Claude Code é `python3` 3.11 ou mais novo no PATH (veja [Claude Code (plugin nativo)](#claude-code-plugin-nativo), em especial a nota de Windows). Os três hooks da skill `eficacia` rodam com `bash` e também chamam `python3`; o timer da skill exige Linux com systemd (`systemctl --user`). Os dois hooks da skill `watchcode` não fazem nada fora do Linux. Quando a skill `tab_pendencias` planeja testes ou auditorias que precisam de ferramentas externas, cada ferramenta é oferecida para instalação com a sua confirmação, no comando adequado ao seu SO (apt/dnf/brew/winget/choco/scoop) e preferindo gerenciadores cross-platform (pip/uv, cargo, npm). Nada é instalado em silêncio.

**Feito para o Claude Code (Anthropic).** O caminho oficial de instalação é o formato de plugin/marketplace do Claude Code (hooks de ciclo de vida, skills, protocolo de subagents). Outros assistentes ou CLIs de código (Gemini CLI, GitHub Copilot CLI, OpenAI Codex, Cursor, Aider, etc.) não são suportados sem adaptação própria.

**Possível conflito com o plugin `caveman`.** O `caveman` comprime a comunicação e pode interferir no reforço de modo e no roteamento deste plugin. O hook de sessão avisa caso detecte os dois ativos ao mesmo tempo. Manter ou desativar o `caveman` é decisão sua; se mantiver os dois, garanta que os pedidos da constelação ainda cheguem ao `/bigtech:bigtech`.

### Modelo e esforço

Os agents vêm com `model: inherit`: cada um roda no modelo da thread que o despacha, então a escolha do modelo segue a sua sessão e as suas instruções. Se as suas instruções definirem como modelo e esforço são escolhidos, elas prevalecem sobre este plugin.

Para fixar um modelo em um agent, edite o campo `model` no cabeçalho de `agents/<slug>.md` (valores aceitos: `inherit`, `opus`, `sonnet`, `haiku`) e ajuste o nível de esforço com `/effort`. O arquivo fica na pasta que o `claude plugin list --json` mostra em `installPath`, e uma atualização do plugin desfaz a edição.

### Documentação

**Wiki (didática, para iniciantes):** a [Wiki do projeto](https://github.com/petrinhu/bigtech_plugin/wiki) tem uma página por agente, hook e skill (os três hooks da `eficacia` estão explicados na página da skill), além de glossário, guia de instalação e de uso passo a passo.

Os manuais de governança acompanham o plugin em `docs/house/` e são injetados no contexto da sessão:

- `docs/house/ORG.md`: manual de governança da constelação (RACI, portes, roteamento de pipeline).
- `docs/house/pipeline_release_1.0.md`: pipeline de release em 12 fases, da ideia ao 1.0.
- `docs/house/lideranca_pipeline_release.md`: teoria de liderança C-level e a constelação nomeada.
- `docs/house/TOOLING.md`: catálogo de ferramentas livres (FOSS) por agent.
- `docs/house/`: contrato de qualidade, testes, agile, checklist de deploy e auditorias.
- `docs/principles/`: princípios de arquitetura, metodologia agile, anti-patterns e limites de hardware.

### Segurança

Os hooks executam código na sua máquina e o `tdd_runner` pode rodar o comando de teste declarado pelo projeto que você abrir (paridade de confiança com `make test`/`npm test`). Antes de usar com repositórios de terceiros, leia [SECURITY.md](./SECURITY.md): modelo de confiança, opt-in e como desativar.

Os três hooks da skill `eficacia` agem enquanto um projeto dorme pelo autopilot (`/autopilot --sleep`), e então só nas sessões que trabalham nesse projeto. O hook de Stop dela também aplica um mínimo de agentes, mas só numa sessão em que você digitou `/bigtech:eficacia --agents N`. O timer da skill só é instalado com o seu sim e continua instalado se você remover o plugin; por isso, rode antes o `vigia.sh remover` da skill. O [SECURITY.md](./SECURITY.md) traz o detalhe.

> **O modo TDD roda como shell um comando definido pelo projeto.** O hook PostToolUse `tdd_runner` é opt-in: só liga quando o projeto que você abrir contém o arquivo `.claude/tdd-guard.json`. Quando está ligado, o `fast_command`/`test_command` declarado nesse arquivo é executado como comando de shell após cada edição. Trate o `.claude/tdd-guard.json` como código confiável (a mesma confiança que você dá a um alvo `make test`/`npm test`) e não ative o modo TDD em repositório de terceiro não-confiável sem antes inspecionar esse comando. Prefira apontar o `test_command` para um executor isolado (container ou sandbox) com limite de processos; rode no host só onde as suas regras permitirem.

### Licença

Distribuído sob a licença [Apache-2.0](./LICENSE).
