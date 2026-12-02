<!--
  docs/house sync
  origem: vault claudebrain / AUDITORIAS.md
  sync_date: 2026-12-02
  hmac_vault_sha256: 93ef36e33c70d31906601cde1638abfb7f74d5f066fdbca492538c365e80832f
  transformacoes: T1=4 T2=0 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# Technical Audits  -  Full Reference

> **Canonical copy** at the vault root. Stable version mirrored at [[Resources/Standards/AUDITORIAS]].

## Cross-references

- Sibling manuals: [[CONTRACT]] · [[TESTES]] · [[AGILE]] · [[DEPLOY_CHECKLIST]]
- Hub: [[Standards]] · [[CLAUDE]]

---

> Operational audit checklists for C++ · Python · Web (PHP/JS/HTML) projects.
> Each item has a priority **CRITICAL · IMPORTANT · COSMETIC**.

> **Test floor.** Tests only for product logic. CI is the gate, once, after the push; without cloud CI, the selective pre-CI ([[TESTES]] T15) is the gate. No mutation testing, sabotage, audits, re-audits, twin sweeps, reviewer question checklists, extra verification scripts or new local gates. Exception: security, privacy and irreversible deploy.

> **How to use this manual.** This is the reference catalog of audit topics by stack. Under the test floor, audits only run in the exception (security, privacy and irreversible deploy): once, after the code they cover, without re-audits, with each finding's fix checked at the gate. The other topics only come in when the user asks; then the skill `tab_pendencias` prunes them by stack in the `AUDITORIAS.md` at the root of the project (`--add_tests_audit`). Check here for the scope of each topic.

> **Missing tool.** Follow the rule in [[TOOLING]] (status legend): a general-purpose command-line tool may be installed with a warning; a library, project dependency, model, extension, browser or service only with the user's permission; never fail silently.

---

## Severity classification

| Priority | Meaning |
|---|---|
| CRITICAL | Blocks release: security failure, personal data leak, data loss |
| IMPORTANT | Fix before the next milestone: relevant technical debt, medium risk |
| COSMETIC | Incremental improvement: style, consistency, low impact |

The icons 🔴 (critical), 🟠 (important) and 🟢 (cosmetic) only appear if the project or the user asks. Without that request, use the severity name in text.

---

## Index

### Part I  -  C++ / Qt6 / MySQL
1. [Master Index and Roadmap](#i1--master-index-and-roadmap)
2. [Architecture  -  4 Layers, SOLID, DRY, TDD](#i2--architecture--4-layers-solid-dry-tdd)
3. [Security  -  Memory Safety, SQL Injection, Binary, LGPD](#i3--security--memory-safety-sql-injection-binary-lgpd)
4. [Modern C++23  -  Types, Concurrency, Move Semantics](#i4--modern-c23--types-concurrency-move-semantics)
5. [Qt6 Specific  -  Signals/Slots, Model/View, QML, i18n](#i5--qt6-specific--signalsslots-modelview-qml-i18n)
6. [MySQL  -  Schema, Queries, EXPLAIN, Migrations, LGPD](#i6--mysql--schema-queries-explain-migrations-lgpd)
7. [Code Quality  -  God Classes, Complexity, Dead Code](#i9--code-quality--god-classes-complexity-dead-code)

### Part II  -  Python / Qt6 / SQLite
10. [Python Architecture](#ii2--python-architecture--4-layers-solid-dry-tdd)
11. [Python Security](#ii3--python-security--sql-injection-passwords-lgpd)

### Part III  -  Web
12. [Web Architecture](#iii1--web-architecture--4-layers-web--solid-dry-tdd-with-phpunit)
13. [REST API Design](#iii5--rest-api-design--verbs-status-codes-auth-openapi)
14. [PHP Hardening + LGPD](#iii7--php-hardening--lgpd--owasp-zap-pipeline-incidents)

---

## See also

- [[TESTES]]: the test procedures (T1-T15) that precede and feed the audit.
- [[DEPLOY_CHECKLIST]]: pre-deploy gates that depend on the security audits.
- The `AUDITORIAS.md` at the root of your project carries the subset the user asked for, pruned by stack.
