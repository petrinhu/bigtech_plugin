---
title: Missing tool policy
description: What an agent does when an external tool it needs is not installed. A general-purpose command-line tool is installed with a notice. A library, project dependency, model, extension, browser or service is installed only with the user's permission, asked for first. OS-agnostic.
---

# Missing tool policy

> The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.

> Guidance for agents: when an external tool you need is not installed, detect it, classify what is missing and never fail silently. A general-purpose command-line tool may be installed with a notice. The other item types are installed only with the user's permission, asked for first. If it cannot be installed, say what is missing and the install command, pause only the step that depends on it, and continue the rest of the task.

This document is the single source for the missing-tool protocol. It applies to any task of any agent: build, lint, document conversion, diagram, scan, profiling, benchmark, or anything else. The catalog of each tool's command lives in [TOOLING](../house/TOOLING.md). This file says what may be installed with a notice and what requires permission first.

This file is auto-loaded at `SessionStart` by the glob `principles/*.md`: the doctrine enters the context at the start of every session.

---

## Doctrine: what is missing decides who authorizes

The question that decides is **what type of item is missing**, not which package manager installs it.

| Type of missing item | Examples | Action |
|---|---|---|
| **General-purpose command-line tool** | `vale`, `jq`, `shellcheck`, `pandoc`, `ripgrep`, `tcpdump` | **May install, with a notice.** Reports what it installed and how, then continues the task. |
| **Library or project dependency** | `pip`, `npm`, `cargo` or `go` package that the project's code imports | **Asks first** via AskUserQuestion. Installs only with the "sim" (yes). |
| **Model** | language, vision or audio model downloaded for local use | **Asks first.** Downloads only with the "sim" (yes). |
| **Extension** | editor extension, IDE plugin, browser extension | **Asks first.** Installs only with the "sim" (yes). |
| **Browser** | Chromium, Firefox, Brave, or the browser binary downloaded for tests | **Asks first.** Installs only with the "sim" (yes). |
| **Service or daemon** | database or Docker running as a service, enabled at boot | **Asks first.** Enabling a service is a decision for the machine's owner. |

When in doubt about the item's type, ask before installing.

---

## Protocol (4 steps)

### 1. Detect, per OS

Before using a tool, confirm that it exists:

- **Unix, macOS, WSL, Git Bash:** `command -v <tool>`
- **Windows (PowerShell):** `Get-Command <tool>` or `where <tool>`
- **Windows (cmd):** `where <tool>`

If it exists, use it. If it does not, go to step 2.

### 2. Classify what is missing

Check [TOOLING](../house/TOOLING.md) for the install command and use the doctrine table to decide the path:

- General-purpose command-line tool: go to step 3.
- Library, project dependency, model, extension, browser or service: go to step 4.

### 3. General-purpose tool: install with a notice

- Choose the lowest-friction package manager that works on the detected OS. When the tool has a
  cross-platform package manager (`pip`/`uv`, `cargo`, `npm`/`pnpm`, `go`), prefer it.
- Install it and tell the user, in one line, **what** you installed and **how** (e.g.: "instalei `vale` via `pip install vale`").
- Confirm that the tool responds (`command -v`) and continue the task.
- Never silent: the installation is always reported.

### 4. Other types: ask first

- Ask via AskUserQuestion, showing the exact command and the package manager available on the user's OS. The recommended option comes first.
- Run the installation only with the user's "sim" (yes).
- Without the "sim" (yes), do not install. Record the step as pending, with a note of what is missing and of the command, and continue with the rest of the task.

---

## Never fail silently

- If the installation cannot be done (no permission, no package manager available, installation error), say in the reply what is missing and the install command.
- A missing tool does not end the whole task. Pause only the step that depends on it; the rest carries on.
- Do not say "não consigo" (I can't) without listing what is missing and the command.

---

## Prefer FOSS and cross-platform package managers

- Prefer FOSS tools.
- When there is a cross-platform package manager (`pip`/`uv`, `cargo`, `npm`/`pnpm`, `go`), prefer it: it works the same on Windows, macOS and Linux.

---

## Detection and package managers per OS (reference)

**Detect whether the tool exists:**

| OS / shell | Command |
|---|---|
| Unix, macOS, WSL, Git Bash | `command -v <tool>` |
| Windows (PowerShell) | `Get-Command <tool>` or `where <tool>` |
| Windows (cmd) | `where <tool>` |

**Package manager to use or offer, per platform:**

| Platform | Package manager(s) |
|---|---|
| Debian, Ubuntu | `apt` |
| Fedora, RHEL | `dnf` |
| Arch | `pacman` |
| openSUSE | `zypper` |
| macOS | `brew` |
| Windows | `winget` (native), `scoop`, `choco` |
| Any (cross-platform, preferred) | `pip`/`uv`, `cargo`, `npm`/`pnpm`, `go` |

On Windows, running Claude Code via WSL makes all Unix commands valid (including `command -v` and the `apt`/`dnf` package managers), so no translation to PowerShell is needed.

---

## Examples

**General-purpose tool, with a notice.** The task asks for prose linting with `vale`, which is not installed. The agent installs `vale` through the cross-platform package manager, notifies the user ("instalei `vale` via `pip install vale`") and runs the lint.

**Model, with a question.** The task asks for local transcription with a speech model, which is not downloaded. The agent does not download the model. It asks via AskUserQuestion, showing the command and the download size, and downloads only with the "sim" (yes).

**Browser, without permission.** The task asks for a UI test with Chromium, which is not installed. The agent asks first. The user answers "não" (no). The agent records the UI test step as pending, with a note of what is missing and of the command, and continues with the other steps of the task that do not depend on the browser.

---

## Where this policy applies

This is the general doctrine. The manuals that describe workflows with tools **reference** this file instead of repeating the protocol (single source):

- [TOOLING](../house/TOOLING.md): catalog of each tool's command. This policy says when to install with a notice and when to ask permission first.
- [TESTES](../house/TESTES.md): test items (`TST-*` / `T*`) that require a tool.
- [AUDITORIAS](../house/AUDITORIAS.md): audit items (`AUD-*` / `A*`) that require a tool.
- [hardware limits](hardware-resource-limits.md): respect the CPU/RAM/GPU caps when running the tool after it is installed.

---

## Quick checklist

- [ ] Detected the tool with the right command for the OS (`command -v` / `Get-Command` / `where`).
- [ ] Classified what is missing: general-purpose tool, or library, dependency, model, extension, browser or service. When in doubt, asked.
- [ ] General-purpose tool: installed it and reported what was installed and how.
- [ ] Other types: asked via AskUserQuestion and installed only with the "sim" (yes).
- [ ] Never installed silently.
- [ ] No permission or no possible installation: said what is missing and the command, paused only the step that depends on the tool and continued with the rest.
- [ ] Preferred FOSS and cross-platform package managers when available.
