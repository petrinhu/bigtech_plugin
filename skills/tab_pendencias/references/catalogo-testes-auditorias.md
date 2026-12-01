# Test and Audit Catalog (embedded)

> GENERIC catalog of test and audit items of the tab_pendencias skill. By default the skill does NOT inject anything from here (test floor):
> it only suggests product-logic tests and, when the project touches security, privacy or irreversible deploy, the
> AUD-SEC audit. The other items come in only when the user asks (--add_tests_audit).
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

`Applies`: `always` | condition (characteristic) | `on request`. Even with `always`, the item
only enters the table when the user asks. T1 is ALWAYS EXCLUDED (covered by the
TDD hook; it never becomes an item in the table).

| ID | Type | Objective (1 line) | Applies | Typical tools |
|---|---|---|---|---|
| (T1) | Unit Tests | isolated module according to spec | EXCLUDED (TDD hook) | QtTest, gtest, pytest, vitest, cargo test |
| TST-T2 | Static Analysis | bugs/bad practice without executing | always | cppcheck+clang-tidy, ruff+mypy, eslint+tsc, clippy, phpstan |
| TST-T3 | Input Fuzzing | parsing of untrusted input | compiled binary | libFuzzer/AFL, atheris |
| TST-T4 | Dynamic Memory Analysis | leaks/UB at runtime | compiled binary | ASan + UBSan |
| TST-T5 | Dependency Scanning | vulnerable/outdated deps | always | trivy/grype, pip-audit, npm audit, cargo audit, composer audit |
| TST-T6 | API Testing | endpoint contracts | network/API | schemathesis, postman/newman, REST client |
| TST-T7 | Binary Scanning | binary hardening flags | compiled binary | checksec, hardening-check |
| TST-T8 | Secrets Verification | committed credential | always | gitleaks, trufflehog |
| TST-T9 | Network Testing | network behavior | network/API | nmap, socket tools |
| TST-T10 | SQL Injection | safe queries | SQL DB | sqlmap + review of prepared statements |
| TST-T11 | Protocol Fuzzing | custom network protocol | network with a proprietary protocol | boofuzz |
| TST-T12 | CVE Search | CVE in the deps | always | trivy, grype, OSV/NVD |
| TST-T14 | Integration (end-to-end) | integrated system against sources of truth | always (almost) | per-stack integration harness |
| TST-T15 | Selective Pre-CI (mirror the CI locally) | run on the machine only what the change touches; with cloud CI it is optional (the CI is the gate, once, after the push); without cloud CI it is the gate, once, before publishing | on request; without cloud CI, before publishing | scripts/preci.sh per stack |

## Audits (consolidated)

Merges the generic audit blocks (A1-A10) with the per-stack themes, deduplicating
by theme. The ID is semantic and stable. `Applies` is the same as in the test tables.

| ID | Theme | Objective (1 line) | Applies | Tools |
|---|---|---|---|---|
| AUD-DISC | Discovery and Modeling | map the surface, assets, threat model | always | OWASP Threat Dragon, C4/DFD diagrams, manual review of surface and assets |
| AUD-ARCH | Architecture and Layers | 4 layers, SOLID, DRY, no dependency violation | always | import-linter (Py), dependency-cruiser (JS/TS), ArchUnit (JVM), deptrac (PHP), clang-tidy (C++), layer review |
| AUD-SEC | Security | memory safety, secrets, SQLi, binary, LGPD/privacy | always | SAST (semgrep, CodeQL, bandit, cppcheck), gitleaks/trufflehog (secrets), trivy/grype (CVE), OWASP ZAP (DAST) |
| AUD-DB | Database | schema, queries, EXPLAIN, migrations, indexes, LGPD | SQL DB | EXPLAIN / EXPLAIN ANALYZE, sqlfluff (SQL lint), review of migrations and indexes, sqlmap (SQLi) |
| AUD-API | API and Contracts | REST verbs, status codes, auth, OpenAPI | network/API | OpenAPI/Swagger validator, Spectral (OpenAPI lint), schemathesis, Postman/newman |
| AUD-UI | UI/UX and Accessibility | contrast, keyboard navigation, WCAG | UI | axe-core, Lighthouse, pa11y, WAVE, WebAIM contrast; in Qt: manual accessibility review |
| AUD-QUALITY | Code Quality | god classes, complexity, dead code, duplication | always | linters (clang-tidy, ruff, eslint, clippy, phpstan), complexity (lizard, radon), dead code (vulture, ts-prune), SonarQube |
| AUD-COV | Test Coverage | meaningful coverage of critical modules | always | lcov/gcov, llvm-cov (C/C++); coverage.py / pytest-cov (Python); c8 / nyc / vitest --coverage (Node/TS); cargo-tarpaulin / llvm-cov (Rust); coverlet (.NET); phpunit --coverage with Xdebug/PCOV (PHP) |
| AUD-DEPS | Dependencies and Coupling | dependency graph, coupling, cycles | always | dependency-cruiser (JS/TS), pydeps / import-linter (Py), cargo-tree (Rust), deptrac (PHP), license-checker; dependency graph review |
| AUD-LANG | Modern Language Idioms | types/concurrency/idioms of the stack | always (Baixa) | clang-tidy (modernize, cppcoreguidelines) (C++), pyupgrade + mypy (Py), clippy (Rust), tsc strict + eslint (TS); idiom review |
| AUD-FRAMEWORK | Specific Framework | patterns of the framework (e.g. Qt signals/slots, model/view, i18n) | app/UI framework | clazy (Qt), django checks / django-stubs (Django), eslint-plugin-react / -vue (React/Vue); framework pattern review |
| AUD-REPORT | Final Audit Report | score 0-100, problem summary, patches | always (consolidates) | manual consolidation + report generator (markdown/HTML); aggregates the findings of the previous audits |

## Creating the project manuals (pruning by stack)

When `./TESTES.md` or `./AUDITORIAS.md` are missing from the project root and the user
asks (`--add_tests_audit`), the skill CREATES them from the templates below, removing the lines
whose `Applies` does not match the detected stack/characteristics. It NEVER overwrites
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

The pruning uses the `Applies` column of the tables above against the stack/characteristics detection.
