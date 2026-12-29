# Phases 1 to 5: agents and gates

> Moved from the `SKILL.md` of `proj_jogo`. Read it when entering each phase.
> Section numbers refer to `SKILL.md`.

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

TDD guard: see "Phase 2" in `SKILL.md`.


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
