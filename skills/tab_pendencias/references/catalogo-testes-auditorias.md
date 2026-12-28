# Test and Audit Catalog (embedded)

> GENERIC catalog of test and audit items of the tab_pendencias skill. By default only `CI-ENXUTO` enters the table (`--create`);
> the other items come in only when the user asks (--add_tests_audit).
> Derived from multi-stack test/audit guides. It does not contain anything specific to a personal system. When the project has its own ./TESTES.md or ./AUDITORIAS.md, they
> take precedence; this catalog is the base/fallback and the source of the manuals that the skill
> creates when the user asks.

## Stack detection

> Signals marked "(content)" are detected by reading the deps/imports of the files (Grep/Read), not only by file name in the root.

By files in the root (via Glob):

| Stack | Signals |
|---|---|
| C/C++/Qt | `CMakeLists.txt`, `*.cpp`, `*.h`, `*.hpp`, `*.pro` |
| Python | `pyproject.toml`, `setup.py`, `requirements.txt`, `*.py` |
| Rust | `Cargo.toml` |
| Node/TS | `package.json`, `tsconfig.json`, `*.ts`, `*.js` |
| Web/PHP | `*.php`, `composer.json`, `public_html/`, `index.html` |

Characteristics (enable conditional types):

| Characteristic | Signals | Enables |
|---|---|---|
| SQL DB | `*.sql`, `migrations/`, sqlite/mysql/psycopg/PDO libs | T10, AUD-DB |
| Network/API | deps/imports of an HTTP framework (flask, fastapi, django, express, actix-web, gin, spring) or use of http.server/socket listen (content) | T6, T9, AUD-API |
| Custom network protocol | raw sockets (socket/bind/recv) with a proprietary non-HTTP protocol (content) | T11 |
| Compiled binary | C/C++/Rust | T3, T4, T7 |
| UI | QML, widgets, HTML, front-end components | AUD-UI |
| App/UI framework | Qt (find_package(Qt), *.pro, *.ui, *.qml) or a framework in the deps (django/flask/fastapi/react/vue/angular/express/spring) (content) | AUD-FRAMEWORK |

## Tests (T1-T15)

`Applies`: condition (characteristic) | `on request`. With `--add_tests_audit`, a condition that matches
the project makes the item a candidate; `on request` enters only if the user names it. T1 is EXCLUDED
(covered by the TDD hook; it never becomes an item in the table).

| ID | Type | Objective (1 line) | Applies | Typical tools |
|---|---|---|---|---|
| (T1) | Unit Tests | isolated module according to spec | EXCLUDED (TDD hook) | QtTest, gtest, pytest, vitest, cargo test |
| CI-ENXUTO | Lean CI | steps of the same CI, not separate items: static analysis, dependency CVE, secrets, selective run | product logic and no selective verification yet (rule in `SKILL.md`) | linter and type checker of the stack, trivy or the audit of the package manager, gitleaks |
| TST-T3 | Input Fuzzing | parsing of untrusted input | compiled binary | libFuzzer/AFL, atheris |
| TST-T4 | Dynamic Memory Analysis | leaks/UB at runtime | compiled binary | ASan + UBSan |
| TST-T6 | API Testing | endpoint contracts | network/API | schemathesis, postman/newman, REST client |
| TST-T7 | Binary Scanning | binary hardening flags | compiled binary | checksec, hardening-check |
| TST-T9 | Network Testing | network behavior | network/API | nmap, socket tools |
| TST-T10 | SQL Injection | safe queries | SQL DB | sqlmap + review of prepared statements |
| TST-T11 | Protocol Fuzzing | custom network protocol | network with a proprietary protocol | boofuzz |
| TST-T14 | Integration (end-to-end) | integrated system against sources of truth | on request | per-stack integration harness |

## Audits (consolidated)

Merges the generic audit blocks (A1-A10) with the per-stack themes, deduplicating
by theme. The ID is semantic and stable. `Applies` is the same as in the test tables.

| ID | Theme | Objective (1 line) | Applies | Tools |
|---|---|---|---|---|
| AUD-DISC | Discovery and Modeling | map the surface, assets, threat model | on request | OWASP Threat Dragon, C4/DFD diagrams, manual review of surface and assets |
| AUD-ARCH | Architecture and Layers | 4 layers, SOLID, DRY, no dependency violation | on request | import-linter (Py), dependency-cruiser (JS/TS), ArchUnit (JVM), deptrac (PHP), clang-tidy (C++), layer review |
| AUD-SEC | Security | memory safety, secrets, SQLi, binary, LGPD/privacy | security, personal data or irreversible deploy | SAST (semgrep, CodeQL, bandit, cppcheck), gitleaks/trufflehog (secrets), trivy/grype (CVE), OWASP ZAP (DAST) |
| AUD-DB | Database | schema, queries, EXPLAIN, migrations, indexes, LGPD | SQL DB | EXPLAIN / EXPLAIN ANALYZE, sqlfluff (SQL lint), review of migrations and indexes, sqlmap (SQLi) |
| AUD-API | API and Contracts | REST verbs, status codes, auth, OpenAPI | network/API | OpenAPI/Swagger validator, Spectral (OpenAPI lint), schemathesis, Postman/newman |
| AUD-UI | UI/UX and Accessibility | contrast, keyboard navigation, WCAG | UI | axe-core, Lighthouse, pa11y, WAVE, WebAIM contrast; in Qt: manual accessibility review |
| AUD-QUALITY | Code Quality | god classes, complexity, dead code, duplication | on request | linters (clang-tidy, ruff, eslint, clippy, phpstan), complexity (lizard, radon), dead code (vulture, ts-prune), SonarQube |
| AUD-COV | Test Coverage | critical modules have tests that matter; no numeric target | on request | lcov/gcov, llvm-cov (C/C++); coverage.py / pytest-cov (Python); c8 / nyc / vitest --coverage (Node/TS); cargo-tarpaulin / llvm-cov (Rust); coverlet (.NET); phpunit --coverage with Xdebug/PCOV (PHP) |
| AUD-DEPS | Dependencies and Coupling | dependency graph, coupling, cycles | on request | dependency-cruiser (JS/TS), pydeps / import-linter (Py), cargo-tree (Rust), deptrac (PHP), license-checker; dependency graph review |
| AUD-LANG | Modern Language Idioms | types/concurrency/idioms of the stack | on request | clang-tidy (modernize, cppcoreguidelines) (C++), pyupgrade + mypy (Py), clippy (Rust), tsc strict + eslint (TS); idiom review |
| AUD-FRAMEWORK | Specific Framework | patterns of the framework (e.g. Qt signals/slots, model/view, i18n) | app/UI framework | clazy (Qt), django checks / django-stubs (Django), eslint-plugin-react / -vue (React/Vue); framework pattern review |
| AUD-REPORT | Final Audit Report | score 0-100, problem summary, patches | on request | manual consolidation + report generator (markdown/HTML); aggregates the findings of the previous audits |

## Creating the project manuals (pruning by stack)

When `./TESTES.md` or `./AUDITORIAS.md` are missing from the project root and the user
asks (`--add_tests_audit`), the skill CREATES them from the templates below, removing the lines
whose `Applies` does not match the detected stack/characteristics and the `on request` ones the user did not name. It NEVER overwrites
an existing manual.

### ./TESTES.md template

```markdown
# Testes do Projeto

> Tipos de teste aplicaveis a este projeto (stack: {STACK}). T1 unitario fica sob o
> hook de TDD, nao listado aqui. Cada tipo pedido vira um item TST-* na tabela de pendencias.

<<linhas de TST-* aplicaveis, no formato: "## TST-T<n> <Tipo>\n<objetivo>\n**Ferramentas:** ...">>
```

### ./AUDITORIAS.md template

```markdown
# Auditorias do Projeto

> Auditorias aplicaveis a este projeto (stack: {STACK}). Cada uma pedida vira um item AUD-*
> na tabela de pendencias, nas ondas finais (downstream de codigo+teste).

<<linhas de AUD-* aplicaveis, no formato: "## AUD-<ID> <Tema>\n<objetivo>\n**Ferramentas:** ...">>
```
