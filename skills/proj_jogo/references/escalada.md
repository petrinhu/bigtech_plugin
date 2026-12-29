# Escalation track (jam → studio)

> Moved from the `SKILL.md` of `proj_jogo`. Read it when the game shows signs of changing level.
> Section numbers refer to `SKILL.md`.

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
