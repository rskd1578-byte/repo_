# Contributing: recipes

Every recipe ends the same way: `python run.py lint && python run.py utest` must pass. CI runs exactly that.
The architecture behind these rules is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Where does my change go?

| I want to... | Edit | Never in |
| --- | --- | --- |
| Add a test case | `tests/<feature>/<suite>.robot` | — |
| Add a test scenario (data) | `features/<feature>/data/datasets/*.yaml` | `.robot` files |
| Describe a business action ("place an order") | `features/<feature>/<feature>.resource` | tests, page objects |
| Call a new endpoint | `features/<feature>/api.resource` (one keyword per endpoint) | public resource, tests |
| Use a new page or locator | `features/<feature>/pages/<page>_page.resource` | anywhere else |
| Add logic (parsing, waiting, building data) | `src/qa_lib/keywords/<component>.py` + `utest/` | `.robot` / `.resource` |
| Talk to new infrastructure (queue, mail, storage) | `src/qa_lib/adapters/` behind a Protocol | keywords, tests |
| Change environment settings | `config/environments/<env>.yaml` | code |
| Add a secret | `.env.example` (name only) + GitHub Environment secret | any committed file |

## Add a test to an existing feature

1. Pick the suite in `tests/<feature>/` (or create one: copy a sibling and change its layer tag).
2. Write the test in the feature's business keywords. If a keyword is missing, add it to
   `features/<feature>/<feature>.resource`, built from the feature's adapters.
3. Tag it: `smoke` if it guards a critical path, plus a ticket tag (`JIRA-123`) if one exists.
4. `python run.py test all -f <feature>` until green.

## Add a scenario for an input channel (XML / Excel / email)

1. Add a case to `features/imports/data/datasets/order_imports.yaml`:
   `orders` (use `customer: auto` for unique ids) and `expect` (`status`, `created`, optional `error`).
2. Add one line per channel suite that should run it, e.g. in `tests/imports/xml_upload.robot`:
   `My New Case Is Imported    my_new_case`.
3. `python run.py check` fails if a case is never used, so the catalogue cannot rot.

## Add a new feature

```bash
python run.py new feature invoices --team billing-team --owner @your-org/billing-team \
    --endpoint "GET /api/invoices/{invoice_id}" --endpoint "POST /api/invoices" --depends-on orders
python run.py new ui invoices invoice_list --url /invoices      # optional: a page object + UI suite
```

This creates `features/invoices/` (manifest, public resource, service object) and `tests/invoices/` (tagged
setup + a starter suite). It also regenerates `.github/CODEOWNERS` and the standard API suite, so every declared
endpoint immediately gets its "requires credentials" test. Starter tests are tagged `wip` (excluded by default):

1. Replace the starter keyword in `invoices.resource` with real use cases.
2. `python run.py test all -f invoices -i wip` until green, then remove `wip`.

## Add or change an endpoint

1. Add it to `endpoints:` in the feature's `feature.yaml`, then `python run.py generate`.
2. Add one keyword for it in `api.resource` (returns the raw response, no assertions).
3. Use it from a business keyword in the public resource.

## Add an environment

1. Copy `config/environments/qa.yaml` to `<env>.yaml` and edit (it is validated against `config/environment.schema.json`).
2. Optional, for the IDE: add `[tool.robot.profiles.<env>]` in `pyproject.toml`.
3. Create a GitHub Environment `<env>` with the secrets from `.env.example`.

## Rules the checker enforces (`python run.py check`)

- Tests import only a feature's public resource (`features/<f>/<f>.resource`) and `core/`.
- A feature uses another feature only through its public resource, and only if `depends_on` lists it; no cycles.
- `core/` never depends on features.
- Browser, RequestsLibrary and DatabaseLibrary are imported only in adapters (`api.resource`, `db.resource`,
  `pages/`, `core/`); Browser only in `core/browser.resource`.
- Adapters do not assert (no "Should" keywords): they return state, and the public resource asserts.
- Every feature has a valid `feature.yaml` and a mirrored `tests/<feature>/` carrying its tags.
- Every scenario in a catalogue is used by a test.
- Generated files (`CODEOWNERS`, `tests/generated/`) match the manifests.
- The test pyramid holds: UI + E2E tests stay fewer than API/DB/file tests.
