# Rules for AI coding assistants (and humans) working in this repo

Run `python run.py lint && python run.py utest && python run.py test all --dryrun` before proposing a change.
All three must pass. Never weaken a lint rule, timeout or assertion to make something pass.

## Where things go
- `tests/`: business-readable test cases only. No locators, URLs, SQL, `Sleep`, or Python.
  Tests import only `resources/domain/*.resource`.
- `resources/domain/`: business keywords. `resources/api/`: one keyword per endpoint, returning the raw
  response. `resources/ui/pages/`: locators + actions for one page. `resources/ui/browser.resource` is the
  only place `Browser` is imported.
- `src/qa_lib/`: all logic (typed, unit-tested in `utest/`). Infrastructure goes behind a Protocol in `adapters/`.
- Scenarios: `data/datasets/*.yaml`. Input files are generated from `data/inputs/templates/`; never commit
  generated files or hand-edit samples in `data/inputs/samples/`.
- Config: `config/environments/<env>.yaml`. Secrets only from environment variables.

## Conventions
- Robot Framework 7 syntax (`VAR`, `RETURN`, inline `IF`). Keywords need `[Documentation]`.
- Tags: layer tag comes from the folder; add `smoke` / `regression`, `owner-<team>`, ticket ids.
  `wip` is excluded; `known-issue` + ticket tag turns a failure into SKIP until the ticket is fixed.
- Test data must be unique per test (`Unique Id`, `Load Test Case`); never depend on another test's data
  or on "latest" records. Tests run in parallel with pabot.
- Wait for conditions (`Wait Until Keyword Succeeds`, `Wait For Event`), never fixed sleeps.
- UI runs in Microsoft Edge only (`channel: msedge`).
- Python: type every signature (mypy strict), raise `AssertionError` with a message that explains the
  failure from the report alone, log with `robot.api.logger`, no `print`.
