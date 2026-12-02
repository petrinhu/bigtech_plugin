---
name: proj_jogo
description: 'Orchestrates game development (game-dev SDLC) in 5 macro-phases, assigning right global agents per stage, with anti-over-engineering protection for prototypes/game jams and escalation track (game jam → small indie → mid indie → AAA). Applies DevSecOps / Shift-Left (cross-cutting security) and game-dev production (pre-prod / production / alpha / beta / gold / live-ops). Use IMMEDIATELY when user says "vou fazer um jogo", "criar game", "game design", "novo jogo", "prototype de jogo", "estruturar projeto de jogo", "game jam", or invokes /bigtech:proj_jogo. NOT for non-game software (use /bigtech:proj_software). Outputs in pt-br.'
---

# proj_jogo: game-dev orchestration with a global squad

Applies the **game-dev macro-flow in 5 phases**, delegating to the global design, art, audio and engineering agents. It includes an **anti-over-engineering gatekeeper** (game jam ≠ AAA), **security shift-left** (proportional), and an **escalation track** for when the game grows from jam to studio.

> **Golden rule:** a 48-hour game jam does not need an ADR, a 200-page art bible, or k8s CI/CD. ALWAYS calibrate by the size matrix.

> **Test floor.** Test only product logic. With cloud CI, the selective CI is the gate and the pre-CI is optional; without cloud CI, the selective pre-CI is the gate. No mutation testing, sabotage, audit, re-audit, twin sweep, reviewer question checklist, extra verification script or new local gate. Exception: security, privacy and irreversible deploy. The phase gates below follow this floor; playtesting is design validation, not a test gate. Verification is selective, and publication goes one part at a time (section 8).

---

## 0. Initial calibration (mandatory)

Before invoking any agent, identify:

| Dimension | Question |
|---|---|
| Size | Solo jam / Hobby / Small indie (2-5) / Medium indie (5-20) / AA (20-50) / AAA (50+) |
| Team | Jam / hackathon / 1-3 people / 3-8 people / 8-25 people / 50+ people |
| Platform | Web / mobile / desktop (Steam/itch) / console / VR/AR / multi-platform |
| Genre + style | (defines the team mix: 3D art? 2D pixel? narrative-heavy? procedural?) |
| Live service? | One-shot / 1 patch / season pass / GaaS / MMO |
| Monetization | Free / Paid / F2P / sub |
| Compliance | None / age rating / loot box regulation / privacy / legal accessibility |
| Multiplayer | Single / local co-op / online co-op / PvP / massive |
| Engine | Unity / Unreal / Godot / GameMaker / RPG Maker / Bevy / custom / proprietary |

Ask 1-3 questions if something is missing. The rest follows from the answers.

---

## 1. Size matrix → agents to invoke

Use the **minimum viable** set.

### Level G0: Game jam / Prototype (1-2 people)
**Agents:** 1-2 specialist agents on demand do the implementation. The main thread only checks: it reads, measures, verifies, dispatches and reports; it never produces. This rule holds without exception, including at G0. A lean team remains the goal (1-2 agents, not a full squad); only the main thread does not write code.
- `bigtech:lead-game-designer` optional, to clarify pillars + core loop in 1 hour
- No separate narrative designer (the same person writes)
- No separate art director (one person decides)
- No `bigtech:engine-graphics-programmer`: the default engine is enough
- **Focus:** find out whether the idea is fun in 48 hours
- No ADR, no bible document, no 50-page GDD
- Document: 1 pillar statement + 1 paragraph pitch
- **Guardrail:** if you cannot get a playable prototype in N hours, simplify the mechanic

### Level G1: Hobby project / small itch.io (1-3 people)
**Active agents:**
- `bigtech:lead-game-designer` (pillars, core loop, simple balance)
- `bigtech:art-director` (light style guide)
- `bigtech:narrative-designer` (architecture) + `bigtech:narrative-writer` (final drafting of dialogue, narrated lore, scene descriptions) if there is a story
- `bigtech:level-designer` optional (if more than one non-procedural level)
- Engineers and artists from the disciplines needed
- `bigtech:compliance-legal` minimal (age rating, basic privacy policy)
- No formal `bigtech:game-producer`: the lead designer coordinates
- No `bigtech:engineering-manager` / `bigtech:engineering-coach` / `bigtech:scrum-master`
- Document: 1-page GDD + short style guide + pillar statement
- **Narrative split:** the designer delivers a beat sheet + dialogue tree with stubs; the writer turns them into final lines + descriptions in prose

### Level G2: Small indie / Steam release (3-8 people)
**Add to G1:**
- `bigtech:game-producer` part-time (milestones, scope)
- `bigtech:audio-designer-composer` (own music + SFX)
- `bigtech:3d-artist-rigger` or pixel artists (depending on style)
- `bigtech:game-animator`
- `bigtech:engine-graphics-programmer` if custom shaders / performance-critical
- `bigtech:qa-engineer` part-time (structured playtests, bug tracking)
- `bigtech:economy-designer` optional (only if F2P / live service)
- `bigtech:accessibility-specialist` optional (CVAA/EAA compliance)
- `bigtech:i18n-l10n-specialist` if localized (recommended for Steam reach)
- Document: modular GDD (vision + pillars + key mechanics + level docs), style bible, audio brief

### Level G3: Medium indie / AA (8-25 people)
**Add to G2:**
- `bigtech:game-producer` full-time + assistants
- `bigtech:engineering-manager` and/or `bigtech:tech-lead`
- `bigtech:scrum-master`
- `bigtech:narrative-designer` dedicated (architecture, dialogue tree graph, foreshadowing tracker, ludonarrative)
- `bigtech:narrative-writer` dedicated (polished dialogue, narrative lore, descriptions, monologue, codex entries)
- `bigtech:level-designer` dedicated (not mixed with gameplay design)
- `bigtech:economy-designer` if monetization is complex
- `bigtech:compliance-legal` regular (cert process, multi-country age rating)
- `bigtech:accessibility-specialist` (legal compliance CVAA/EAA)
- `bigtech:data-engineer` + `bigtech:data-scientist` if telemetry/analytics
- `bigtech:security-engineer` (anti-cheat, login, IAP, save protection)
- Document: vision doc + pillars + full style bible + lore bible + tech doc

### Level G4: AAA / large studio (50+ people)
**Full game-dev squad + software support:**
- Everything in G3 + `bigtech:ml-engineer` (if ML in-game: matchmaking, anti-cheat, recommendation)
- Full `bigtech:devops-sre` (build farm, telemetry, live ops infrastructure)
- Formal `bigtech:engineering-coach`
- Outsourcing structures (`bigtech:game-producer` + art)
- Regulated compliance (PEGI/ESRB/IARC, loot box laws, GDPR/LGPD, console cert TRC/TCR)
- Document: vision pillar pyramid + design bibles (systems, narrative, world, character, art, audio) + tech architecture + production schedule + RAID risk log + live ops plan

---

## 2. The 5 macro-phases (game-dev)

### Phase 1: Conception, Systems Design, Specification

**G0:** 1 hour of pillars + 1 paragraph pitch.
**G1:** 1-page GDD + light style guide.
**G2+:** vertical slice planning.

**Agents:**
- `bigtech:product-manager` (if there is a commercial vision; optional at G0/G1 hobby)
- `bigtech:lead-game-designer`: pillars, MDA, core loop, primary mechanics
- `bigtech:narrative-designer`: story, dialogue tree, atmosphere
- `bigtech:art-director`: style guide, palette, lighting bible
- `bigtech:ux-ui-designer`: journey, UI, HUD
- `bigtech:ux-writer`: voice/tone, in-game microcopy
- `bigtech:accessibility-specialist`: game accessibility (CVAA/EAA, color, remappable controls)
- `bigtech:software-architect`: technical architecture (engine choice, networking, save format)
- `bigtech:hardware-engineer`: if custom hardware (arcade, proprietary device)
- `bigtech:security-engineer` (**Shift-Left**): threat model (cheat, account, IAP, save tampering)

**Gates:**
- Pillars written and testable
- Core loop validatable in a prototype
- Target aesthetic declared (MDA)
- Style guide v0 + 1 scene in a color script
- One-way-door decisions recorded (engine, networking model, save format)
- Threat model proportional (G0 = skip; G2+ = light; G3+ = full)

### Phase 2: Implementation

**Agents:**
- `bigtech:engineering-manager` (G3+)
- `bigtech:scrum-master` (G2+)
- `bigtech:engineering-coach` (G4)
- `bigtech:tech-lead` (G3+)
- `bigtech:backend-engineer` (if there is a server: matchmaking, leaderboard, cloud saves)
- `bigtech:frontend-engineer` (if there is a companion web app / launcher)
- `bigtech:mobile-engineer` (if mobile)
- `bigtech:embedded-firmware-engineer` (if custom hardware / arcade / cartridge)
- `bigtech:level-designer`: blockout / greybox → playtest → iteration
- `bigtech:3d-artist-rigger`: modeling + UV + rig + PBR texturing
- `bigtech:game-animator`: locomotion, combat, facial, game feel
- `bigtech:engine-graphics-programmer`: rendering, shaders, performance, physics, memory
- `bigtech:audio-designer-composer`: SFX + adaptive music + mix
- `bigtech:security-engineer` (**cross-cutting**): anti-cheat, server-side IAP validation, save tamper protection

**TDD guard (arm it once the project has product code):**
- Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/tdd_init.py" write <project root>` once the project already has product code (for example, at the end of the scaffold, after the first production code and its test exist). Do not run it in an empty root. It creates `.claude/tdd-guard.json` with the preset of the detected language (python-pytest, cpp-ctest, go-test, rust-cargo, node-npm, node-vitest, node-jest, php-phpunit, dotnet-test), an explicit test command and the stack's excludes (declarative UI, OS pass-through adapters, throwaway prototypes, one-off scripts, config and build, assets). It never overwrites an existing file.
- Exit 3: if the root has no product code yet, run it again later without asking. If product code already exists and the stack has no preset, or the root is ambiguous (more than one stack with a preset, for example Cargo.toml plus a package.json with a real test script): ask the user via AskUserQuestion which stack runs the tests, or to write the test command by hand (recommended), or to leave the project without the guard. Do not invent a preset and do not pick a stack by order.
- Do not approve the config yourself, and do not write the trust store. Show the user the exact line and ask them to run it in their own terminal (it needs a TTY and the typed root): `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/tdd_trust.py" approve <project root>`. Until the user approves, the guard stays inactive.
- Commit `.claude/tdd-guard.json` with the project's first commit (`git add -f` when `.claude/` is ignored).
- TDD here means behavior first, in short red-green-refactor cycles inside the slice, only for product logic (domain rules, endpoints, bug fixes), per `TESTES`. Keep the excluded paths declared in the file; widen an exclude only with the reason written next to it.

**Gates per milestone:**
- **First playable:** core loop playable end-to-end
- **Vertical slice:** 1 complete level at target quality
- **Alpha:** all features implemented (placeholder content OK)
- **Beta:** content-complete, balance pass, localization in
- **Gold/RC:** cert passed (TRC console), no critical bug

### Phase 3: Data, AI, MLOps (game-specific)

**G0/G1:** usually empty.
**G2+:** active if telemetry/analytics/ML.

**Agents:**
- `bigtech:data-engineer`: telemetry pipeline (gameplay events → warehouse)
- `bigtech:data-scientist`: playtest analysis, churn modeling, segmentation, data-driven balance
- `bigtech:ml-engineer`: in-game models (matchmaking, recommendation, DDA, anti-cheat ML, procedural)
- `bigtech:economy-designer`: mathematical modeling of currency / sinks / inflation
- `bigtech:security-engineer` (**cross-cutting**): model security (anti-cheat), PII in telemetry, prompt injection if in-game LLM

### Phase 4: Quality, Security, Compliance, Docs

**Agents:**
- `bigtech:qa-engineer`: structured playtests and testing of game logic (regression, balance) in CI; performance testing only on request
- `bigtech:security-engineer` (**formal gatekeeper**): pentest, cert prep, IAP security, save protection, anti-cheat
- `bigtech:compliance-legal`: ESRB/PEGI/IARC age rating, loot box laws (BE/NL/CN), GDPR/LGPD, console TRC/TCR, OSS licenses
- `bigtech:technical-writer`: manual + tutorial + release notes + internal dev docs

**Gates:**
- Playtests N≥30 with validated hypotheses
- Green gate with the game-logic test (with cloud CI, the selective CI is the gate and the pre-CI is optional; without cloud CI, the selective pre-CI is the gate)
- Cert submitted + passed
- Age rating obtained (IARC/ESRB/PEGI)
- Loot box compliance verified per market
- Manual + tutorial + release notes ready

### Phase 5: Continuous Integration, Operation, Live Ops

**Agents:**
- `bigtech:devops-sre`: build farm (Unity Cloud Build / custom Unreal pipeline / Jenkins), CI/CD, infrastructure telemetry, live ops monitoring, hotfix rollout
- `bigtech:i18n-l10n-specialist`: locale, RTL, ICU, localized voice acting, on-screen text reviewed in-country
- `bigtech:economy-designer`: live ops balance (seasonal, events, store rotation)
- `bigtech:game-producer`: milestone cert + post-launch roadmap + season planning
- `bigtech:security-engineer` (**cross-cutting**): live SecOps (reactive anti-cheat, IAP fraud detection, account takeover defense)

**Gates:**
- Build pipeline stable, under N min
- Live telemetry (DAU, retention, balance metrics)
- Hotfix process tested
- Post-launch roadmap S1-S2 defined

---

## 3. Security shift-left (security-engineer cross-cutting)

`bigtech:security-engineer` acts in **all 5 phases**:

| Phase | Game-specific action |
|---|---|
| 1: Conception | Threat model: cheaters, exploiters, IAP fraud, save tampering, account hijack |
| 2: Implementation | Server-authoritative design; server-side IAP validation; selective client obfuscation; HMAC in communication |
| 3: Data/AI | Anti-cheat ML; telemetry with minimal PII; opt-in tracking |
| 4: QA | Targeted pentest (server, save, IAP); security cert (console TRC) |
| 5: Operation | Live SecOps; automated ban wave; fraud detection; secure account recovery |

**Calibration:** G0 = not needed; G1 = basic checklist; G2+ = anti-cheat + IAP security; G3+ = full (server-authoritative + telemetry + IR).

---

## 4. Anti-over-engineering (game-specific)

**Before invoking an agent, layer or system, ask:**

1. **Will it improve fun?** Every mechanic/system must answer this. If not, cut it.
2. **Is the cost of implementing it greater than the value to the player?** A super-realistic weather system nobody notices = cut.
3. **Does a pillar need this?** Every feature serves at least 1 pillar. If not, out.
4. **Will it survive playtesting?** Fancy systems rarely survive "nobody uses it".

### Game-dev over-engineering smells

| Smell | Correction |
|---|---|
| Custom engine before a prototype | Use Unity/Unreal/Godot: always |
| Procedural generation to avoid level design | Level design first; procedural on top of validated level design |
| Crafting system + complex economy in a 5-hour single-player game | Cut; direct loot |
| Multiplayer netcode before the single-player mechanic works | Single-player first |
| Huge branching dialogue system before the vertical slice | Linear first |
| 50 enemies before 1 fun enemy | Polish 1 → then vary |
| Save system with 30 slots before the core loop is closed | 1 save first |
| In-game editor before the game exists | Hard-code first |
| Modding framework before release | Post-release |
| Achievements / leaderboard before gameplay is validated | Wait |
| Elaborate tutorial before the loop is fun | Organic learning sandbox |
| AAA cutscene when the art is programmer-art | Coherence > isolated polish |
| Skill system with 100 nodes before the vertical slice | 3-5 nodes first |

### Anti-over-engineering principles for games

- **Prototype before doc.** The 200-page epic GDD kills projects.
- **Greybox/blockout first.** Art on a level that plays.
- **One well-polished mechanic > 10 mediocre mechanics.**
- **Cutting is a virtue.** Every cut takes production courage.
- **The vertical slice proves viability.** Without a vertical slice, the project is theater.
- **Playtest > intuition.** A hypothesis + 5 playtesters catches 85% of the problems.
- **The chosen engine is a one-way door.** Be careful; but choose early and commit.

---

## 5. Escalation track (jam → studio)

The game grows. Recognize the signals and migrate incrementally.

### Signals that indicate migration

**G0 → G1:**
- Prototype fun confirmed at the jam
- You want to continue after the jam
- 1-3 people with a closed scope

**Actions:** introduce written pillars, a light style guide, a 1-page GDD, a bug tracker (an issue list in git is enough), a simple playtest plan.

**G1 → G2:**
- It will ship published (Steam/itch/console)
- Team stabilized at 3-8 people
- Production with formal milestones and more than one delivery cycle

**Actions:** part-time game-producer, formal milestones (vertical slice, alpha, beta, gold), structured QA, own audio, robust art bible, basic compliance (age rating).

**G2 → G3:**
- Multiple teams
- Live service or regular content updates
- Multi-country compliance (including loot box law)
- Mandatory console cert

**Actions:** full-time game-producer, EM + tech leads, scrum master, dedicated narrative + level designers, formal security/anti-cheat, telemetry/analytics, accessibility legal compliance, full localization.

**G3 → G4:**
- Team of 50+
- Multi-engine teams (motion capture, procedural, ML)
- Simultaneous multi-platform
- MMO/GaaS live ops

**Actions:** matrix structure; dedicated engine team; in-game AI/ML team; formal DevOps; full regulated compliance; multi-region live ops.

### Refactoring to support growth

- **An early engine choice is a one-way door:** choose considering the production horizon, not the jam
- **Save format / serialization from D1 with versioning:** makes patches easier
- **Versioned telemetry event schema** from the first published release
- **Server-authoritative if there is multiplayer:** from the first multiplayer prototype (refactoring later is expensive)
- **Modular content pipeline** (DLC, season pass, mods) planned at G2; mandatory at G3+
- **Localization-friendly from D1** (no string concatenation; ICU MessageFormat / native engine): even if you do not localize in v1

---

## 6. Quick templates per level

### G0/G1: 1-page GDD
```markdown
# [Title]
## Tagline (1 sentence)
## Pillars (3-5)
## Target aesthetic (MDA, 2-3 of the 8 sources of fun)
## Core loop (30s-2min)
## Meta loop (session + long-term)
## Platform + typical session
## References (with differentiator)
## Success metric (1 number)
```

### G2+: modular GDD
[Invoke `bigtech:lead-game-designer`: full template embedded]

### G2+: light style guide
[Invoke `bigtech:art-director`]

### G2+: pillar statement
```markdown
**Pillar 1: [Name] -- [1 sentence]**
- Means: ...
- Decides: YES ..., NO ...
```

### G2+: light threat model
```markdown
# Threat Model -- [Game]
## Assets: accounts, saves, IAP, leaderboards, proprietary content
## Actors: cheater, exploiter, fraudster, leaker
## Top 5 risks + mitigation
## Server-authoritative: YES/NO on critical decisions
```

---

## 7. How to use this skill

1. **Identify the level** (G0-G4) with 1-3 questions if needed
2. **Map which agents** to invoke according to the matrix
3. **Arm the TDD guard** when the project has product code (Phase 2, "TDD guard")
4. **Execute the phases** with agents only where they add value: prototype before doc
5. **Apply proportional security shift-left** (G0 = nothing; G2+ = anti-cheat + IAP)
6. **Check game-dev over-engineering smells** (custom engine, premature multiplayer, etc.)
7. **Recognize escalation signals** and migrate incrementally
8. **Pillars decide.** Every feature: "which pillar does this serve?"
9. **Playtesting validates.** Specific hypotheses + 5+ playtesters; observe more than you ask
10. **Always prefer the correct agent** over generating content / decisions generically
11. **Follow section 8** when dispatching agents, verifying and publishing builds

## 8. Orchestration, verification and publication

### Agent orchestration

- **Querying and reading stay in the session**, without opening an agent; every code change still goes to a specialist agent.
- **C-level decides and writes the service order, without editing anything.** The order is closed: the files the agent may touch and may not touch, the behavior, the test that proves it, the done criterion, the prohibitions, and "report in at most N lines", with N from 3 to 6.
- **The operational agent delivers the SHA on the branch and stops.** The merge into the main branch is done by an operational agent, and main reviews. When paused, the agent stops at a clean point: a commit of what is green, a patch of the rest, and the path of the patch in the report.
- **Resume the same agent** via SendMessage to continue, correct or unblock its work, instead of dispatching a new one from scratch.
- **User pending items** (decisions and confirmations waiting on the user) **go together in a single AskUserQuestion**, with up to 4 questions and multiSelect, never as a loose text list.
- **"Resolve with clevel"** delegates the decision to the C-level of the domain, and it is recorded as "to ratify" until the user confirms.
- **A single decisions file, append-only:** a new entry at the end, never rewritten; a correction becomes a new entry that points to the previous one.
- **Watch for the notification** of the agent's or tool's end, without short polling.
- **Cheap worktree:** `git worktree add --no-checkout` and, inside it, only the files of the slice (sparse-checkout); dependencies and assets already downloaded come in via symlink, without downloading again.
- **Before writing the cause of a failure in the brief, read the assertion that failed.**
- **At the end of the wave, look at `/usage` per agent type**, to see where the cost went.

### Selective verification (pre-CI and CI)

Rule of thumb: a verification must not cost more than the change it checks.

- **Run what the change touches** since the last published build: the tests tied to the files changed through the import graph **and** through the file paths that the tests, and their helpers, cite in text. A test that opens a file and reads its text does not appear in the import graph; one that reads a file without citing its path runs whenever code or tests change.
- **Security and privacy always run** (anti-cheat, save, IAP, personal data), whatever the change.
- **Everything runs** when the build tool, the test tool or the publication tool changes, the project or engine configuration changes, or a dependency changes, or when there is no earlier build to compare against.
- **Stop at the first error and show the time of each step**, to find the step that weighs the most and cut only the waste.
- **With cloud CI, CI stays selective and the pre-CI is optional.** Without cloud CI, the pre-CI does this job, under the same rules.

### Cloud CI

- **Concurrency with cancel-in-progress on the same branch:** a new push cancels the old run of the same branch. Never for deploy or release: the deploy workflow and the release tag run are never canceled.
- **Dependency cache keyed by the lock file** (`actions/setup-python` with `cache: pip` and `cache-dependency-path` pointing at the dependency file, or `actions/cache` keyed by the lock hash).
- **A docs-only push skips the tests, but the secret scan and the privacy gate always run.** The test job is skipped when the change touches only docs that no test reads as text; the secret and privacy jobs have no such filter. `paths-ignore` on the whole workflow would also skip security.

### Publication: one part at a time

- **The build is only born after green.** Verification runs first; the version commit, the tag and the store package are created only with it green. If it fails, nothing is committed or tagged. There is no rehearsal that repeats the full verification before the real publication; certification and store beta stay where the platform requires them.
- **One part at a time, in a queue.** Each part is prepared in its own worktree, with its own branch, and the main branch only receives the part at the moment it is published. A rejected part goes back alone for repair, and the queue moves on.
- **History and changelog (patch notes) recorded beforehand.** The publication is only released after checking that the commit with the version entry exists.
- **Nobody touches the main branch before reading the confirmation of the previous publication**, the registry line that says it went live.
- **The merge is short and separate.** The check of the previous publication runs in one command; the join of the next part, in another, after reading the result.
- **Package** (AppImage, Flatpak, installer, store build) **only at the tag**, never on every push.

### Safe deploy

- **Short smoke test after the deploy.** A quick health check in production right after each publication. If it fails twice in a row: automatic rollback, without waiting for a decision. The first failure only rechecks.
- **A production error becomes a notice to the user.** A new production error is reported immediately, with the symptom and the rollback state.
- **Dependabot for security updates.** It opens the update; the CI tests it and the user approves it before the merge.
- **A feature flag for a half-deployed part.** A new part is born off and only turns on with the user's approval.
- **A part branch lasts at most one day.** A part that goes past one day is split.

### Native build (C/C++, CMake, Qt)

Applies where the game or engine compiles native code; the values are configurable examples.

- **Shared compilation cache:** `ccache` in a single folder, shared by all worktrees (`CCACHE_DIR=/var/tmp/ccache`), and the build outside the code tree (`cmake -B <build folder>`).
- **Selective ctest:** only the targets that depend on the changed files, through the CMake graph. Everything runs when `CMakeLists.txt`, the toolchain or the preset changes.
- **Qt widget test with `QT_QPA_PLATFORM=offscreen` runs on the host**; only what needs a real window is isolated.
- **Memory ceiling adjustable per project:** linking a large C++ project may need more than the default ceiling.
- **Fast linker** (`mold`) where the project accepts it.
- **Precompiled header** (`target_precompile_headers`) only for stable headers that rarely change.
- **`-ftime-trace`** (Clang) once before optimizing build time, to measure where it goes.

### Heavy work on the machine

The engine build, the suite, the test with a window and the container follow section 11 of [`hardware-resource-limits`](../../docs/principles/hardware-resource-limits.md). Where the `pesado` queue exists, every heavy job goes through it, one at a time on the machine; the queue already reserves cores for the system and applies the memory and process ceiling and the minimum priority, so nothing is added on top. Without the queue, nothing serializes heavy jobs across agents: the fallback only caps each job, with `timeout` and `nice -n 19`. In both cases: publication first, waiting without a loop, a windowless test on the host with those limits, and whatever opens a window isolated. Pass this on in the service order of whoever runs heavy work.

## Ecosystem integration

- Agents are called as `bigtech:<name>` and triggered according to the matrix
- 10 of them are game-dev specific: `bigtech:lead-game-designer`, `bigtech:narrative-designer`, `bigtech:level-designer`, `bigtech:art-director`, `bigtech:3d-artist-rigger`, `bigtech:game-animator`, `bigtech:engine-graphics-programmer`, `bigtech:audio-designer-composer`, `bigtech:economy-designer`, `bigtech:game-producer`
- Skill **`/bigtech:proj_software`**: for non-game components (tools, launcher, backend)
- Skill **`/bigtech:tab_pendencias`**: backlog
- **GitHub Actions**: CI pipeline (`.github/workflows/`)
- Default language: **pt-br** output (technical terms kept in the original: pillar, MDA, core loop, vertical slice, alpha, beta, gold, RC, live ops)

## Authority

The user is the supreme and sovereign leader of this organization (the CEO of your bigtech). In case of doubt or more than one option, ask via **AskUserQuestion** (recommended option first), never decide alone.

The user's instructions (the global CLAUDE.md and the project's CLAUDE.md, and the rules they reference) take precedence over this plugin's manuals, agents and reminders in any conflict. Where they diverge, follow the user's.
