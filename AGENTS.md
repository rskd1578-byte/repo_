# Rules for AI coding assistants (and humans) working in this repo

Before proposing a change, run `python run.py lint && python run.py utest && python run.py test all --dryrun`.
All of them must pass. Never weaken a lint rule, architecture check, timeout or assertion to make something pass.
Recipes for common changes: CONTRIBUTING.md. Architecture and reasoning: docs/ARCHITECTURE.md.

## Structure (feature modules, Clean Architecture dependency rule)
- `tests/<feature>/`: test cases only. Import only `features/<feature>/<feature>.resource` and `core/`.
  Cross-feature flows go in `tests/journeys/`. `tests/generated/` is generated: never edit it.
- `features/<feature>/<feature>.resource`: the feature's PUBLIC business keywords (use cases).
- `features/<feature>/api.resource`, `db.resource`, `pages/`: PRIVATE adapters. They return state, never assert.
- `features/<feature>/feature.yaml`: manifest (owners, team, depends_on, endpoints). After editing: `python run.py generate`.
- `features/<feature>/data/`: datasets (scenario catalogues), templates, samples, xsd, schemas.
  Reference them as `<feature>/<name>`.
- `core/`: shared plumbing (environment check, API session, browser). Never depends on features.
- `src/qa_lib/`: all logic, typed and unit-tested in `utest/`; infrastructure behind Protocols in `adapters/`.
- `src/qa_tools/`: repo tooling (check, generate, scaffold). Use `python run.py new feature|ui` for new code.

## Conventions
- Robot Framework 7 syntax (`VAR`, `RETURN`, inline `IF`). Keywords need `[Documentation]`.
- Tags: the layer tag (`api`/`ui`/`db`/`files`/`e2e`) goes in the suite file; feature and owner tags come from
  `tests/<feature>/__init__.robot`. Add `smoke` / `regression` and ticket ids. `wip` is excluded;
  `known-issue` plus a ticket tag turns a failure into SKIP.
- Test data must be unique per test (`Unique Id`, `Load Test Case`). Never depend on another test's data or on
  "latest" records: tests run in parallel with pabot.
- Wait for conditions (`Wait Until Keyword Succeeds`, `Wait For Event`), never fixed sleeps.
- UI runs in Microsoft Edge only (`channel: msedge`).
- Python: type every signature (mypy strict), raise `AssertionError` with a message that explains the failure
  from the report alone, log with `robot.api.logger`, no `print`.
