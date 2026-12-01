# Universal architecture and principles
> The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.


Applicable to **every new project** and as a refactoring target for existing projects. Deviations must become a tracked item in the pending-items table.

Related principles: [anti-patterns](anti-patterns.md) · [agile methodology](agile-methodology.md). Engineering manuals that detail the flow: [CONTRACT](../house/CONTRACT.md), [TESTES](../house/TESTES.md), [AGILE](../house/AGILE.md).

## Architecture in 4 layers

Every solution, even a small one, separates into four layers with one-way dependency (each layer depends only on the layers below it, never the reverse):

1. **Front**: interface with the user or external system. HTML/CSS/JS on the web; QML/widgets in native desktop apps; flags/argv in the CLI. No business logic, no SQL, no cryptography.
2. **Mid**: orchestration and protocol. REST endpoints, controllers, use cases, glue. Receives input, validates it, calls back, returns the response. No domain rule embedded.
3. **Back**: domain and application services. Business rules, repositories, cryptography/auth/persistence helpers. Does not know HTTP or widgets; it can be invoked from a CLI, web or GUI.
4. **Foundation**: infrastructure. DB schema and migrations, configs/secrets outside the source code, web server or service configuration (`.htaccess`/nginx/systemd), cron, 3rd-party integrations (SMTP, captcha, analytics), build, CI/CD, observability.

Directory and naming conventions must reflect this separation (e.g.: `assets/` `api/` `lib/` on the web; `view/` `controller/` `domain/` `infra/` in the backend; `ui/` `app/` `core/` `platform/` in a desktop app). Cross-layer leaks (SQL in the view, business rule in the controller, cryptography in the foundation) are debt (open an audit item in the pending-items table).

## SOLID

- **S**ingle Responsibility: each class/module/function has **one** reason to change.
- **O**pen/Closed: open for extension, closed for modification. New functionality becomes a new class or method; it does not edit the existing one.
- **L**iskov Substitution: subtypes honor the contract of the supertype. No `if (x instanceof X)` branching behavior.
- **I**nterface Segregation: small, specific interfaces. Clients do not depend on methods they do not use.
- **D**ependency Inversion: depend on abstractions; dependency injection over direct creation. Mocks/fakes in tests only work if the code respects this.

Knowingly violating a principle is allowed **with a comment explaining why**. Violating it unknowingly is debt.

## DRY (Don't Repeat Yourself)

- **Rule of 3**: on the third occurrence of the same pattern, extract. Before that, accept duplication so as not to create a premature abstraction (WET, Write Everything Twice, is better than a wrong abstraction).
- Distinguish **real duplication** (same reason to change) from **coincidence** (they look similar today and diverge tomorrow). Do not unify coincidences; that produces an abstraction that fits no one.
- Every DRY refactoring must explicitly name the "common reason to change", not just the code similarity.

## Mandatory TDD (red / green / refactor)

For all behavioral code (domain rule, endpoint, adapter with logic, production script):

1. **Red**: write the test **first**, run it, and see it fail. The test describes the desired rule before any implementation exists. Without a red test, there is no license to write production code.
2. **Green**: minimal code to make the test pass. No elegance, no optimization. Sole goal: get out of red.
3. **Refactor**: clean up while keeping all tests green. Rename, extract, simplify. The tests guarantee that nothing broke.

Short cycle (ideally under 10 min per iteration). **Coverage is not a goal**; test-driven change is. A bug fix always starts with a test that reproduces the bug in red; only then comes the fix.

Exceptions (throwaway prototype, ad-hoc script, adapter that only forwards) must be declared explicitly; they do not become the default.

## See also

- Universal anti-patterns to avoid: [anti-patterns](anti-patterns.md).
- Agile methodology and work decomposition: [agile methodology](agile-methodology.md).
- Engineering flow detail: [CONTRACT](../house/CONTRACT.md) · [TESTES](../house/TESTES.md) · [AGILE](../house/AGILE.md).
