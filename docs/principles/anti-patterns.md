# Universal anti-patterns
> The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's.


Practices to refuse in **every project**. They apply to any agent of the constellation and to the operator.

Related principles: [architecture and principles](arquitetura-principios.md) · [agile methodology](agile-methodology.md). The commit flow and the quality gate are in [CONTRACT](../house/CONTRACT.md).

## Git and versioning

- `--no-verify` on commits without an explicit request. The pre-commit/pre-push hooks exist for a reason; skipping the gate hides regressions.
- `git push --force` to `main`/`master` (refuse unless authorized). Rewriting published history breaks everyone's clone.
- Do not rewrite commits; fix in a new commit.

## Text and style

- **em-dash (codepoint U+2014) and en-dash (codepoint U+2013) in text that the end user reads rendered**. It is a mark of generative AI that nobody writes by hand in technical text, and it makes the material look "vibe-coded". Replace with: a comma for short pauses, a semicolon between independent clauses, a colon before an explanation, parentheses for asides, and a plain hyphen (ASCII character `0x2D`) for compounds and ranges. It applies to **user-facing** content (published HTML, `README.md`, `CHANGELOG.md`, site/landing pages, marketing material). **Internal** content (code, comments, configs, planning files and notes, scripts, tests, third-party dependencies) does not require the rule to be applied automatically; manual review covers it. Whoever maintains a local blocking hook may automate it, but the style rule applies even without a hook.
- Emojis in code or technical documentation only with an explicit request from the user.

## Scope and files

- Creating **unrequested** planning or intermediate-analysis `.md` files. Ephemeral working notes pollute the repo; canonical planning lives in the `TODO.md` (see [agile methodology](agile-methodology.md)).
- Deleting folders conventionally reserved for reference material (`exemplos/`, `examples/`, `references/`, `docs/externos/` or similar) without confirmation. That material is usually preserved on purpose.
- Adding dependencies, refactoring beyond the request, or introducing abstractions "for the future" in surgical tasks. YAGNI: the small task solves only what was asked.

## External source of truth

- **Modifying ANY canonical file outside the project directory**, regardless of extension or type (image, PDF, DOCX, MD, TXT, LOG, JSON, YAML, SQL, prompt, dataset, fixture, example, manual, template, any reference asset). Files kept outside the project repo and used as the **source of truth** (example, manual, prompt, reference log, advisory material) are untouchable and serve as a fallback if the project's internal copy gets corrupted. **Do not classify by file type:** the rule covers everything outside the project root that is used as a reference.

  Correct procedure:
  1. copy the file to the project's standard folder (`assets/img/`, `assets/templates/`, `references/local/`, `prompts/`, `examples/`, or similar according to the repo's convention);
  2. modify **only** the internal copy;
  3. bump the cache buster or version if it is a published asset.

  **Before touching any reference file outside the project, ALWAYS ask the user for explicit permission and warn them of the risk** ("se modificarmos esse arquivo, deixamos de ter cópia íntegra para restaurar; tem certeza?"). It covers ANY file type, with no exceptions by extension.

## Diagnosis and tests

- Writing the cause of a failure in a report or briefing without first reading the assertion that failed.
- Treating a network failure as the cause, or redoing a release over it, without rechecking twice.
- A test that zeroes an environment variable the real gate uses. If the test needs another value, it changes only in its own process.
- Stopping a process by text pattern (`pkill -f`): the pattern also matches the command that invoked it and can take down your own terminal. Stop by pid or by process group. Locks, ports and heavy jobs are covered in [hardware resource limits](hardware-resource-limits.md), section 11.

## See also

- Architecture, SOLID, DRY and TDD: [architecture and principles](arquitetura-principios.md).
- Agile methodology and backlog in `TODO.md`: [agile methodology](agile-methodology.md).
- Commit flow and quality gate: [CONTRACT](../house/CONTRACT.md).
