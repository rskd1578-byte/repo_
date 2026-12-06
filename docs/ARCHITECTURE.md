# Robot Framework Automation Repo: Architecture & Python Coding Standards

As of 6 Dec 2026. Living version: the Claude doc of the same name. This file is the in-repo copy.

## Summary

The automation repo is organised the way the largest Python projects organise extensions, and governed by
Clean Architecture's Dependency Rule:

- **One folder per product feature.** Home Assistant has 1,604 integrations, Airflow 78 providers, transformers 570 models.
- **One manifest per feature.** Owners, dependencies and endpoints live in `feature.yaml`.
- **Mirrored test folders.** `tests/<feature>/` matches `features/<feature>/`.
- **A scaffolder.** `python run.py new feature|ui` generates new code.
- **An architecture checker.** `python run.py check` enforces the rules in CI instead of in code review.

Logic lives in a typed, unit-tested Python package (`qa_lib`). `.robot` files are a thin, business-readable layer. One entry point (`run.py`) runs everything the same way on a laptop and in GitHub Actions.

On a fresh clone the scaffold passes 7 static gates and 36 unit tests. It then runs 33 tests in parallel against a bundled stub backend:
- REST API (contract, errors, generated security checks)
- file imports (XML upload, Excel upload, XML by email)
- UI, DB, XML/XSD exports, events
- an end-to-end journey

| Decision | Choice | Why |
| --- | --- | --- |
| Top-level structure | `features/<name>/` vertical slices + `core/`, tests mirrored in `tests/<name>/` | Screaming architecture; Fowler's domain-oriented modules; HA/Django/Airflow practice |
| Dependency direction | tests → feature public resource → private adapters → core/libraries | Clean Architecture's Dependency Rule, checked in CI |
| Feature metadata | `feature.yaml` (owners, team, depends_on, endpoints) | Generates CODEOWNERS, tags and standard tests (HA manifest.json, Airflow provider.yaml) |
| Baseline tests | Generated standard suite per declared endpoint | LangChain standard-tests, transformers ModelTesterMixin, yt-dlp `_TESTS` |
| New code | `python run.py new feature|ui` scaffolder; CI proves generated code passes every gate | HA `script.scaffold`, Django `startapp`, Scrapy `genspider` |
| Rules | `python run.py check` architecture checker | HA hassfest, Django system checks, transformers `utils/check_*.py` |
| Where logic lives | Python package `src/qa_lib`, not `.robot` files | Typed, unit-testable, reviewable by backend developers |
| Library assembly | PythonLibCore `DynamicCore` with small component classes | One `Library` import, many single-purpose files (Browser, SeleniumLibrary) |
| Infrastructure access | Adapters behind a `Protocol` (events: HTTP stub or Kafka; email: SMTP) | Dependency Inversion; swap by config, never by editing tests |
| Web UI | Browser library (Playwright) 21.x driving Microsoft Edge only (channel `msedge`) | Auto-waiting, isolated contexts, tracing |
| Test data | Feature-scoped YAML scenario catalogues; input files generated per test | One scenario runs on every input channel; parallel-safe |
| Config | YAML per environment, schema-validated at load; secrets only from env vars | Same suites hit local, dev, QA and staging; fail fast on bad config |
| Dependencies | `uv.lock` + PEP 735 `[dependency-groups]` | Every transitive version pinned, same locally and in CI |
| Quality gates | Robocop 9, RobotCode analyze, Ruff, mypy strict, architecture check, pytest, `robot --dryrun` | Catch errors before any test runs |
| Parallelism | pabot via `run.py -p N`, parallel-safe test data | Faster runs without flaky collisions |
| CI | GitHub Actions: PR gates + scaffold probe + smoke on the stub; nightly/dispatch on deployed envs | Fast feedback on every PR; real-environment coverage after deploys |

Pinned versions (from PyPI, 27 Nov 2026):
- Robot Framework 7.5.1, Browser 21.1.0, RequestsLibrary 0.9.7, DatabaseLibrary 2.5.0
- PythonLibCore 4.6.0, pabot 5.2.2, Robocop 9.4.0, RobotCode 2.8.0

## Architecture principles: Clean Architecture and Fowler, applied to test automation

An acceptance-test codebase has the same shape as an application: business rules in the middle, I/O at the edges. So the same principles apply. The table maps each one to where it shows up here and what enforces it.

| Principle (source) | What it says | How this repo applies it | Enforced by |
| --- | --- | --- | --- |
| Dependency Rule (Robert C. Martin, [The Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html), 2012) | Source code dependencies point only inward; inner circles know nothing about outer ones | tests → `features/<f>/<f>.resource` → `api`/`db`/`pages` adapters → `core/` + libraries. `core/` never imports a feature | `check`: dependency_rule, framework_libraries |
| The four circles (same source) | Entities, use cases, interface adapters, frameworks & drivers | **Entities:** scenario catalogues and data builders (`qa_lib.testdata`). **Use cases:** a feature's public resource. **Adapters:** service objects, page objects, DB access, `qa_lib.adapters`. **Frameworks & drivers:** Browser, RequestsLibrary, DatabaseLibrary, SMTP, Kafka, the system under test | `check`: framework libraries only in adapters |
| Data crossing boundaries (same source) | Pass simple data structures across boundaries, not framework objects | Public keywords return plain dicts (`A Valid Order Is Placed`, `Order Details`). Raw HTTP responses stay inside the feature that owns the endpoint | Adapters are private: `check` rejects tests importing them |
| Screaming Architecture ([Martin, 2011](https://blog.cleancoder.com/uncle-bob/2011/09/30/Screaming-Architecture.html)) | The top-level structure says what the system does; frameworks are tools | Top level is `features/orders`, `features/imports`, `features/auth`. Robot libraries are hidden inside adapters | `check`: tests mirror features |
| SOLID: Dependency Inversion, Interface Segregation | Depend on abstractions; keep interfaces small | `EventSource.poll`, `EmailSender.send` Protocols; config picks the implementation | mypy strict |
| Component principles: Common Closure, Acyclic Dependencies, Stable Dependencies (Martin, *Clean Architecture*, 2017) | What changes together lives together; no dependency cycles; depend towards stability | A feature's keywords, pages, contracts and data sit in one folder. `depends_on` must be acyclic. Features depend on `core/`, never the reverse | `check`: acyclic dependencies, core independence |
| Domain-oriented modules ([Fowler, PresentationDomainDataLayering](https://www.martinfowler.com/bliki/PresentationDomainDataLayering.html)) | Once layers grow, split into domain modules that are layered inside | Each `features/<f>/` holds presentation (`pages/`), domain (`<f>.resource`) and data (`api`, `db`) | Layout + `check` |
| Page Object ([Fowler](https://martinfowler.com/bliki/PageObject.html)) | Fowler favours no assertions in page objects, except checks of a page's invariants | Page objects and service objects return state; the public resource asserts. `Open X Page` checks only the page title | `check`: adapters_do_not_assert |
| Gateway and Service Stub (Fowler, *PoEAA*) | Wrap external resources; replace them with a stub for testing | `api.resource` files are gateways; `tools/stub_sut.py` is a service stub | — |
| Contract Test ([Fowler](https://martinfowler.com/bliki/ContractTest.html)) | Test doubles must be checked against the real service | The same suites run against real environments in `acceptance.yml`, so the stub cannot drift unnoticed. JSON schemas should come from the Spring Boot OpenAPI spec | Acceptance workflow |
| Test Pyramid (Cohn; Fowler; Vocke, [The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html)) | Many low-level tests, few broad-stack tests through the UI | Unit tests for `qa_lib`/`qa_tools` at the base, then 30 API/DB/file tests, then 4 UI/E2E tests | `check`: test_pyramid fails if UI + E2E outnumber service-level tests |

## What the top Python projects taught us

Nine of the most-starred production Python projects were cloned and read on 6 Dec 2026. Star counts come from the GitHub API. Scrapy, Airflow and pytest are smaller but central to plugin and test architecture. They share one idea: **make the unit of extension a self-describing folder, then generate and check everything else from it.**

| Project | How it organises extensions | Adopted here as |
| --- | --- | --- |
| [home-assistant/core](https://github.com/home-assistant/core) (92.7k★) | 1,604 integrations, each a folder with `manifest.json` (codeowners, dependencies); `tests/components/<x>/` mirrored; `script.scaffold` templates; `hassfest` validates manifests and generates CODEOWNERS | `features/<f>/feature.yaml`, mirrored `tests/<f>/`, `run.py new`, `run.py check` / `generate` |
| [django/django](https://github.com/django/django) (91.3k★) | Apps with `AppConfig`; `startapp` templates; management commands per app; `global_settings` overridden by project settings; system-check framework at startup | Feature modules, template scaffolding, layered config validated at load (`config/environment.schema.json`) |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) (105k★) | Type-driven dependency injection; 491 documentation examples, each executed by tests (344 test files) | Typed `qa_lib`; CI's scaffold probe executes the generated code instead of trusting it |
| [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp) (213k★) | 976 extractor classes, each declaring its own `_TESTS` data; `test_download.py` generates tests from them; a CONTRIBUTING recipe for adding a site | Endpoints declared in `feature.yaml` generate standard tests; CONTRIBUTING.md recipes |
| [huggingface/transformers](https://github.com/huggingface/transformers) (170k★) | 570 models in `models/<m>/`, tests mirrored in `tests/models/<m>/`; `ModelTesterMixin` common tests; `add-new-model-like` CLI; 20+ `utils/check_*.py` consistency checks | `core/standard_checks.resource` + generated suite; `qa_tools.checks` |
| [langchain-ai/langchain](https://github.com/langchain-ai/langchain) (150k★) | `standard-tests` package: each integration subclasses e.g. `EmbeddingsIntegrationTests` and supplies only configuration | "Declare config, inherit the suite": endpoints → standard security tests |
| [scrapy/scrapy](https://github.com/scrapy/scrapy) | Spiders, pipelines and middlewares as components; `genspider` with four templates; explicit settings priorities (default < command < addon < project < spider < cmdline) | Several scaffold kinds (`new feature`, `new ui`); explicit config precedence: YAML < environment variables < CLI flags |
| [pytest-dev/pytest](https://github.com/pytest-dev/pytest) | Everything is a plugin, even its core (52 hook specs); `conftest.py` setup layered per directory | `__init__.robot` per feature folder layers setup and tags |
| [apache/airflow](https://github.com/apache/airflow) | 78 providers, each with `provider.yaml`, its own docs and tests; 185 custom pre-commit checks, many enforcing import boundaries | Manifests per feature; import-boundary rules in `check`, also run by pre-commit |

**Deliberately not adopted (yet):**
- Runtime plugin discovery (entry points / pluggy): one repo doesn't need it.
- Separately installable packages per feature, as LangChain and Airflow do: worth it only once several repos share features.
- Home Assistant's quality-scale tiers per integration: a good next step once real features exist (e.g. bronze = API happy path, silver = + negative cases, gold = + UI + contract).

## Repository layout and dependency rules

The top level names the product's features. Each feature is a module with layers inside. Dependencies point one way: towards `core/` and the libraries, never back.

```text
            run.py  (same command locally and in CI)
               │
   tests/<feature>/*.robot        specifications: business-readable test cases
               │  imports only ▼
   features/<feature>/<feature>.resource     USE CASES: the feature's public keywords
               │
   ┌───────────┼───────────────┬──────────────────┐
   api.resource    pages/*.resource    db.resource     qa_lib (inputs, files, email, events)
   (gateway)       (page objects)      (data access)   ADAPTERS: return state, never assert
               │
   core/ (session, browser, setup) + RequestsLibrary / Browser (Edge) / DatabaseLibrary / SMTP / Kafka
               │                                       FRAMEWORKS & DRIVERS
   System under test (stub locally, deployed environment in CI)
```

```text
robot-automation/
├── features/                     one folder per product feature (vertical slice)
│   └── orders/
│       ├── feature.yaml          manifest: name, description, owners, team, depends_on, endpoints
│       ├── orders.resource       PUBLIC use cases; the only file tests import
│       ├── api.resource          private service object: one keyword per endpoint
│       ├── db.resource           private read-only DB access
│       ├── pages/                private page objects
│       └── data/                 schemas/, xsd/, datasets/, templates/, samples/ for this feature
├── core/                         shared plumbing: setup, api_session, browser, standard_checks
├── tests/
│   ├── __init__.robot            root: environment health check, default Test Timeout
│   ├── <feature>/                mirrors features/; __init__.robot carries feature-<f> + owner-<team> tags
│   ├── journeys/                 cross-feature end-to-end flows (the only place several features meet)
│   └── generated/                GENERATED from manifests: standard API checks; never edit
├── src/qa_lib/                   Python keyword library: keywords/ components, adapters/, listeners/
├── src/qa_tools/                 repo tooling: repo model, checks, generate, scaffold + templates/
├── utest/                        pytest for qa_lib and qa_tools (incl. one test per architecture rule)
├── config/                       variables.py, environments/*.yaml, environment + feature JSON schemas
├── tools/stub_sut.py             local stand-in for the backend (HTTP + SMTP)
├── docs/ARCHITECTURE.md          this document
├── CONTRIBUTING.md               recipes: add a test, scenario, endpoint, feature, environment
├── AGENTS.md                     short rule list for AI coding assistants
├── run.py, pyproject.toml, uv.lock, .github/ (CODEOWNERS generated, workflows, dependabot)
```

| File | May import | Must not |
| --- | --- | --- |
| `tests/<f>/*.robot` | `features/<f>/<f>.resource`, `core/*` | another feature's resources (use `journeys/`), private adapters, framework libraries |
| `tests/journeys/*.robot` | any feature's public resource, `core/*` | private adapters |
| `features/<f>/<f>.resource` | its own adapters, `qa_lib`, public resources of features in `depends_on` | framework libraries directly, another feature's private files |
| `features/<f>/api.resource`, `db.resource`, `pages/*` | framework libraries, `core/*` | keywords that assert ("... Should ...") |
| `core/*` | libraries | anything in `features/` |
| `tests/generated/*` | `core/standard_checks.resource` | hand edits |

Robot Framework itself makes imported keywords transitively visible, so it can't enforce these boundaries. `python run.py check` does, using Robot's parser. Each rule has a unit test that breaks it on a copy of the repo.

## Developer workflows

| Task | Command or file | Typical size |
| --- | --- | --- |
| New test for an existing feature | `tests/<f>/<suite>.robot`, using the feature's public keywords | 3–10 lines |
| New input scenario (XML/Excel/email) | one entry in `features/imports/data/datasets/order_imports.yaml` + one line per channel suite | 5 lines |
| New endpoint | `feature.yaml` → `python run.py generate` (security test appears) → one keyword in `api.resource` | 10 lines |
| New feature | `python run.py new feature <f> --team <t> --endpoint "GET /api/..."` | generated, passes all gates |
| New page | `python run.py new ui <f> <page> --url /path` | generated, passes all gates |
| Find out who reviews a change | `.github/CODEOWNERS` (generated from manifests) | — |

Step-by-step recipes are in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Python architecture

Treat `qa_lib` like a production library: an installable `src/` package, small components, infrastructure behind interfaces, side effects in listeners. If you know Spring, the mapping is direct:
- components are `@Service` beans
- adapters are ports and adapters
- the variable file is `@ConfigurationProperties`

**1. One installable package, `src/` layout.** `uv sync` (or `pip install -e .`) puts `qa_lib` on the path for Robot, pytest, mypy and the IDE alike. No `sys.path` hacks, no `Library ../../libraries/foo.py` relative imports.

**2. One Robot library, many components (DynamicCore).** `QaLibrary` is assembled from single-purpose classes. Adding a component means one file plus one line in `__init__`.

```python
class QaLibrary(DynamicCore):
    ROBOT_LIBRARY_SCOPE = "GLOBAL"
    ROBOT_LIBRARY_VERSION = __version__

    def __init__(self) -> None:
        # Plain constructor injection: components that need each other get the shared instance.
        testdata, files = TestDataKeywords(), FileKeywords()
        self.messaging = MessagingKeywords()
        super().__init__([testdata, files, InputFileKeywords(testdata, files), EmailKeywords(), self.messaging])
```

**3. Adapters for infrastructure.** Keywords depend on a `Protocol`, never on a client SDK. Config chooses the implementation, and optional dependencies (Kafka, Postgres drivers) are imported lazily, so local runs need none of them.

```python
class EventSource(Protocol):
    def poll(self) -> list[dict[str, Any]]: ...


ADAPTERS: dict[str, Callable[..., EventSource]] = {"http": HttpFeedSource, "kafka": KafkaSource}
```

**4. Side effects live in listeners.** Reporting, Slack/Jira posts and metrics are Listener API v3 classes registered in `[tool.robot]`. Keywords never post anywhere. The scaffold's `ResultSummaryListener` writes per-test JSON.

**5. Use the libraries; write Python only for gaps.** HTTP comes from RequestsLibrary, browsers from Browser, SQL from DatabaseLibrary. `qa_lib` holds what those don't do:
- XSD and JSON-schema validation
- input-file generation and email delivery
- event waiting
- parallel-safe data builders

**6. Repo tooling is a package too.** `src/qa_tools` holds the repo model, the architecture checks, the generators and the scaffolder with its templates. It is typed, linted and unit-tested like `qa_lib`: `utest/test_architecture.py` has one test per rule.

**7. The runner is code too.** `run.py` uses only the standard library plus Robot's API, and works on Windows, macOS and Linux. It is typed and linted like the rest. It owns process concerns, so the YAML in `.github/` stays a thin wrapper:
- stub lifecycle
- pabot vs robot
- re-run and merge
- report metadata
- CI job summary

## Python coding standards for keyword libraries

Every rule below is enforced by a tool or shown in the scaffold, so review comments can point at code, not opinions.

| Area | Standard | Scaffold example |
| --- | --- | --- |
| Keyword shape | `@keyword` methods, snake_case, verb phrases; one job each; assertions named `... Should ...` | `xml_should_be_valid_against_xsd` |
| Types | Every signature typed; mypy `strict`. Robot converts arguments from these hints, so types are behaviour, not decoration | `amount: float = 49.99` arrives as a float from `.robot` |
| Return values | Return plain data (dict, list, str, Path), never client objects | `wait_for_event` returns the matched event dict |
| Failure messages | Raise `AssertionError` with everything needed to debug from the report alone: expected, actual, all violations, context | XSD and JSON-schema keywords list every violation with line or JSON path |
| Waiting | No `time.sleep` as synchronisation. Poll a condition with a deadline, then fail with what was seen | `wait_for_event(timeout=10, **expected)` |
| State | Library scope chosen deliberately (`GLOBAL` / `SUITE` / `TEST`); no module-level mutable state | `QaLibrary.ROBOT_LIBRARY_SCOPE = "GLOBAL"` |
| Test data | Unique, run-scoped values so parallel runs and shared envs never collide | `unique_id()` = `prefix-<QA_RUN_ID>-<8 hex>` |
| Optional deps | Imported inside the adapter that needs them; declared as extras (`--extra kafka`, `--extra postgres`) | `KafkaSource.__init__` imports `confluent_kafka` |
| Security | Hardened parsers for generated files; secrets never logged; Ruff `S` (bandit) rules on | `XMLParser(resolve_entities=False, no_network=True)`; `Fill Secret` for passwords |
| Logging | `robot.api.logger` (`info`, `debug`), never `print`; log the decision, not the noise | "Matched event: ..." |
| Docs | Docstring per keyword: what it checks plus an example. It becomes the `libdoc` page | `wait_for_event` docstring shows the Robot call |
| Unit tests | Every component tested with pytest in `utest/`, without a backend; run before any Robot suite | 16 tests, 0.3 s |

Two bugs these rules caught while the scaffold was built:

- `unique_id` first used 4 hex characters. The uniqueness unit test failed at 500 ids (birthday collisions), which would have been an intermittent failure under pabot. Now 8.
- `build_order_payload(customer_id="")` silently replaced the empty string with a generated id, so the "customerId is required" negative test could never fail. It now treats `None` and `""` differently, with a unit test pinning it.

## Robot code standards

`.robot` files should read like acceptance criteria. Use Robot Framework 7 syntax only (`VAR`, `RETURN`, inline `IF`), formatted by Robocop.

- **Test names are the spec.** "Created Order Can Be Read Back", not "Test_001". Test-case `[Documentation]` is optional; keyword documentation is mandatory (Robocop `DOC01` on).
- **Tags carry meaning.** The layer tag goes in each suite file; feature and owner tags come from the feature folder's `__init__.robot` and must match `feature.yaml`:
  - layer tags: `api`, `ui`, `db`, `files`, `e2e`, plus `security` for the generated suite
  - feature tags: `feature-<f>`; owner tags: `owner-<team>`
  - suite tags: `smoke`, `regression`
  - channel tags: `channel-xml`, `channel-excel`, `channel-email`
  - ticket links look like `JIRA-123`
  - `wip` is excluded by default; `known-issue` turns a failure into SKIP until its ticket is fixed
- **Templates for data-driven cases.** Four invalid payloads go through one `[Template]` instead of four copied tests.
- **Seed through the API, verify through the channel under test.** UI tests create orders via the API, then assert in the browser. That is faster, and the test fails only for UI reasons.
- **One import point per library.** Browser is imported only in `core/browser.resource`, with no config-dependent import arguments. Runtime settings use keywords such as `Set Browser Timeout`.
- **Adapters don't assert.** Service objects (`POST Order`), page objects (`Get Order Row Status`) and DB access (`Get Stored Order Statuses`) return state, and the feature's public keyword decides what is correct. That follows Fowler's PageObject advice and lets negative tests reuse the same adapters. The only exception is a page invariant check when opening a page.
- **One browser per suite, one context per test.** `New Context` in Test Setup gives isolated cookies and storage. `tracing=retain-on-failure` keeps Playwright traces only for failures.
- **No `Sleep`.** Browser auto-waits, and async checks use `Wait For Event` or `Wait Until Keyword Succeeds` with a bounded timeout. Every test also has a `Test Timeout` from config.
- **DB is read-only.** Verify persisted state; never create test data with SQL on a shared environment.

## Configuration, environments and secrets

Configuration enters Robot through exactly one door, `config/variables.py:<env>`, and secrets never live in the repo.

| What | Where | Local | CI |
| --- | --- | --- | --- |
| Non-secret settings (URLs, timeouts, browser channel, DB host, adapters, email relay) | `config/environments/<env>.yaml` | `local.yaml` points at the stub | same files |
| Secrets (`APP_USER`, `APP_PASSWORD`, `DB_*`, `KAFKA_*`, `SMTP_*`) | Environment variables only | `.env` (git-ignored, from `.env.example`) | GitHub Environment secrets per target |
| One-off overrides | Env vars read by `variables.py` | `UI_HEADLESS=false`, `UI_CHANNEL=chrome` | rarely needed |
| Robot options per env | `[tool.robot.profiles.<env>]` | IDE profile picker | `run.py --env` |

- A missing secret fails the suite setup with one message that says how to fix it ("copy .env.example to .env" / "add it as a repository secret"), instead of 50 confusing 401s.
- `Environment Should Be Up` in the root `__init__.robot` checks `/actuator/health` first, so a down environment shows as one clear failure.
- Adding an environment means one YAML file, plus a profile if the IDE should offer it. No test changes.

## API test scenarios

Every endpoint is tested against the same checklist. Protocol behaviour lives in each feature's `tests/<f>/api.robot` and in the generated standard suite. Business outcomes live in the feature's other suites, so a status-code change and a business-rule change fail in different, obvious places.

| Category | What we assert | Scaffold tests |
| --- | --- | --- |
| Contract | Response body matches its JSON schema (`additionalProperties: false`), correct `Content-Type`, `Location` on 201/202 | `Created Order Can Be Read Back`, `Accepted Upload Returns 202 With Location And Contract-Valid Body` |
| Security | Every endpoint returns 401 `problem+json` without credentials. Generated from the endpoints in each `feature.yaml`, so declaring an endpoint is enough | `tests/generated/standard_api.robot` (6 tests) |
| Validation | 400 with `problem+json` and a `detail` naming the field; data-driven via `[Template]` | `Invalid Orders Are Rejected With Problem Details` (4 rows) |
| Not found | 404 for unknown ids, same error format | `Order For Unknown Id Returns 404`, `Unknown Import Returns 404` |
| Idempotency / duplicates | Same business key twice gives 409 and names the key | `Same Import Reference Twice Is Rejected With 409` |
| File upload protocol | 415 wrong type, 400 empty file, 413 over the size limit, multipart part name | `Invalid Uploads Are Refused` (3 rows) in `tests/imports/api.robot` |
| Async processing | 202 then `PROCESSING`; poll the status resource with a bounded timeout until `COMPLETED` / `REJECTED`. Never `Sleep` | `Import Should Finish` keyword, used by every import test |
| Side effects | What the API promised actually happened: rows persisted, event published, report exported, created orders read back field by field | `tests/orders/persistence.robot`, `report_export.robot`, `Import Should Match Case` |
| Cross-channel | Data created through the API appears in the UI | `Order Created Via API Is Listed In The UI` |

To add next, once the real API is known:
- authorisation: 403 for a valid user without the role
- pagination and filtering
- optimistic locking: 409/412 on stale updates
- rate limits: 429
- a contract check generated from the Spring Boot OpenAPI spec, so each feature's `data/schemas/` never drifts from the code

## Test data and input files

Scenarios live once, as data, in a YAML catalogue. Input files (XML, Excel, email attachments) are generated per test from templates, never hand-made and never shared between tests. One case therefore runs on every input channel, and parallel runs cannot collide.

Test data belongs to the feature it describes, and is referenced as `<feature>/<name>` (e.g. `imports/order_imports`):

```text
features/imports/data/
├── datasets/order_imports.yaml   scenario catalogue: one case = orders + expected outcome
├── templates/
│   ├── order_import.xml.j2       XML layout (Jinja2, autoescaped)
│   └── order_import.xlsx         Excel layout: B1 reference, row 3 headers, rows 4.. orders
├── samples/                      static files a generator must not produce
│   ├── malformed.xml             not well-formed
│   └── wrong_namespace.xml       schema-invalid; ${reference} substituted per test
├── xsd/order_import.xsd          inbound contract (also checks our own generated files)
└── schemas/import.schema.json    JSON schema for the import API response

results/<run>/inputs/<suite>/<test>/  every file actually sent, linked from log.html
```

| Kind of data | Where it lives | Rule |
| --- | --- | --- |
| Scenario (what to send, what must happen) | `features/<f>/data/datasets/*.yaml` | Named cases with an `expect` block; reviewed like code; `check` fails on unused cases |
| Generated input file | Built at runtime from `features/<f>/data/templates/` | Unique import reference and customers per test; kept with the report |
| Static sample | `features/<f>/data/samples/` | Only for inputs a generator can't or mustn't make: malformed files, anonymised production files. Copied, never edited in place |
| Reference data that must already exist (e.g. a real customer master) | `config/environments/<env>.yaml` | Read-only; never modified by tests |
| Secrets | Environment variables | Never in data files |

**A case, and how a test uses it:**

```yaml
negative_amount:
  description: Business rule - amount must be positive (schema-valid, rule-invalid)
  orders:
    - {customer: auto, amount: "10.00", currency: EUR}
    - {customer: auto, amount: "-5.00", currency: EUR}
  expect: {status: REJECTED, created: 0, error: "order 2: amount must be > 0"}
```

```robotframework
*** Settings ***
Test Template    Import Via Excel Upload Should Behave As Catalogued

*** Test Cases ***                                    CASE
File With One Negative Amount Is Rejected Entirely    negative_amount
```

Every channel keyword runs the same four steps, so a case means the same thing whether it arrives by upload or by email:

1. `Load Test Case    imports/order_imports    <case>` reads the case. It injects a unique import reference and replaces `customer: auto` with unique ids (`<prefix>-<run id>-<random>`).
2. `Create XML Input File` / `Create Excel Input File` renders it from the feature's template. Generated XML is validated against the XSD first, so a broken template fails as a test-data error, not as a misleading system error.
3. The file is delivered: `POST /api/imports` (multipart), or attached to an email sent to the ingest mailbox.
4. `Import Should Match Case` polls until processing ends. It checks status, error text and the number of orders, then reads every created order back through the orders feature and compares customer, amount and currency with the input.

**Email channel.** Email is just another delivery adapter (`EmailSender` protocol, SMTP implemented). Locally, the stub includes an SMTP inbox, so email tests run on a laptop.

When email goes live:
- add `smtp_host`, `smtp_port`, `starttls` and `to` (the system's ingest mailbox) to each environment's YAML
- add `SMTP_USER` / `SMTP_PASSWORD` to `.env` and GitHub Secrets
- if the mailbox is Microsoft 365 with SMTP disabled, add a Graph sender behind the same protocol; no test changes

Tests find the import by the unique reference inside the file, never by "latest email", so a shared mailbox is safe.

**Adding a scenario** = one YAML entry plus one line in each channel suite that should run it. **Adding a format** (e.g. CSV) = a template, a `Create CSV Input File` keyword and a channel template keyword; the catalogue is unchanged.

## Static analysis, formatting, typing and pyproject.toml

Every tool is configured in `pyproject.toml`, and `python run.py lint` runs the same seven gates as CI in the same order: Robocop lint, Robocop format, RobotCode analyze, Ruff lint, Ruff format, mypy and the architecture check. Use Robocop for both linting and formatting. Robotidy is deprecated as a standalone tool and became Robocop's formatter in Robocop 6.

| Gate | Tool | Checks | pyproject section | Local command |
| --- | --- | --- | --- | --- |
| Robot lint | Robocop 9.4 | Naming, docs, tags, unused/duplicate, complexity, assignment consistency | `[tool.robocop.lint]` | `robocop check tests resources` |
| Robot format | Robocop 9.4 (former Robotidy) | Separators, alignment, section order | `[tool.robocop.format]` | `robocop format` |
| Robot static analysis | RobotCode 2.8 | Unresolved keywords, imports, variables, without running | `[tool.robot]` | `robotcode -p local analyze code` |
| Python lint | Ruff | 20 rule families incl. bugbear, bandit (`S`), pylint (`PL`), pathlib, timezone-aware datetimes, complexity | `[tool.ruff]` | `ruff check .` |
| Python format | Ruff formatter | Black-compatible formatting | `[tool.ruff]` | `ruff format .` |
| Python types | mypy (strict) | Full type coverage of `src`, `config`, `run.py` | `[tool.mypy]` | `mypy` |
| Unit tests | pytest | `qa_lib` behaviour | `[tool.pytest.ini_options]` | `python run.py utest` |
| Architecture rules | `python run.py check` (`qa_tools.checks`) | Dependency rule, feature boundaries, manifests, acyclic `depends_on`, unused datasets, stale generated files, test pyramid | `[tool.qa]` + `config/feature.schema.json` | `python run.py check` |
| Keyword resolution | `robot --dryrun` | Every keyword exists, argument counts match | uses `[tool.robot]` | `python run.py test all --dryrun` |

**Robot Framework itself does not read `pyproject.toml`; RobotCode does.** RobotCode reads `robot.toml` or `[tool.robot]` in pyproject, and every Robot CLI option has a key there, including profiles per environment. The scaffold uses `[tool.robot]` as the single source. `run.py` translates it into CLI options for `robot` and `pabot` (pabot does not read it). The RobotCode VS Code/PyCharm extension uses it for keyword navigation and run/debug.

**mypy or ty:** mypy is configured `strict` and passing. Astral's newer checker `ty` comes from the same team as Ruff. Trial it next to mypy as a non-blocking CI job; replace mypy only when ty covers your strictness needs.

**Reproducible installs:** `uv.lock` pins every transitive dependency, as in the Browser and Robocop repos. Dev tools are a PEP 735 `[dependency-groups] dev`, and CI installs with `uv sync --locked`. Dependabot updates the lock weekly.

**Pre-commit:** `.pre-commit-config.yaml` runs the same tools on staged files from your virtualenv, so local and CI versions never drift.

Deliberate Robocop policy choices:
- keyword docs are required, because keywords are the team's API
- test-case docs are not (`ignore = ["missing-doc-test-case"]`)
- line length is 140

## Parallel execution and test data isolation

`python run.py test regression -p 4` runs pabot with 4 processes; `-p 1` (default) is plain `robot`. The scaffold's 33 tests run across 6 processes in about 14 s wall-clock. Parallelism only pays if tests are independent, so these rules are part of the architecture, not an afterthought:

1. **Suites are the unit of parallelism.** pabot splits by suite by default. Keep suites independent and roughly even in duration. Use `--testlevelsplit` only when every test in a suite is self-contained.
2. **No shared mutable data.** Every test creates its own data with `Unique Id` / `Load Test Case` (run id + random suffix) and asserts only on what it created. Never "the first row" or "the latest order".
3. **Truly shared resources are locked.** For a single shared account or a rate-limited sandbox, use `PabotLib` (`Acquire Lock` / `Release Lock`, or value sets), not ordering assumptions.
4. **Setup cost is per process.** `__init__.robot` setups run once in each pabot process. Keep them cheap (sessions, browser launch) and idempotent.
5. **Artefacts stay separate.** Per-process output lives in `pabot_results/<n>/`. Screenshots and traces are collected with `--artifacts png,zip --artifactsinsubfolders`, and the merged `output.xml` drives the report and the CI job summary.
6. **Re-run, don't retry blindly.** `--rerun-failed` re-runs only the failures of the last run and merges them with `rebot --merge`. CI does this once, and the report shows both attempts, so flaky tests stay visible instead of being hidden by retries.
7. **Concurrency per environment in CI.** The acceptance workflow has `concurrency: acceptance-<env>` with `cancel-in-progress: false`, so two runs never fight over the same QA data.

**Input files under parallel runs.** Four rules keep file-based tests safe at any process count. This was verified at 8 processes, 3 runs in a row, with no collisions.

- **Unique business keys in every file.** Each generated file carries its own import reference and customers (`imp-<run id>-<random>`), so duplicate detection (409) never fires across tests by accident.
- **One folder per test.** Files are written to `results/<run>/inputs/<suite>/<test>/`. Suite plus test name is unique in a run, so two pabot processes never write the same path, and the merged log links to every file.
- **One run id for all processes.** `run.py` sets `QA_RUN_ID` before starting pabot (`gh<run id>` in CI) and records it in the report metadata. Everything a run created on a shared QA environment can be traced, or cleaned up, by that prefix.
- **Look up by what you sent.** Email tests never read "the latest import". They query `GET /api/imports?reference=<their reference>`, so a shared ingest mailbox is safe.

## Local-first workflow and GitHub Actions CI

Nothing runs in CI that you cannot run on your laptop with the same command. The workflow YAML only installs dependencies and calls `run.py`.

**Local, first run (about 2 minutes):**

```bash
python run.py setup        # installs uv if missing, creates .venv from uv.lock, Browser library deps
.venv\Scripts\Activate.ps1  # Windows PowerShell (macOS/Linux: source .venv/bin/activate)
python run.py lint         # the 7 static gates (incl. architecture check)
python run.py test smoke   # starts the stub, runs smoke, stops the stub
python run.py test imports -p 4      # XML, Excel and email imports in parallel
python run.py test e2e --headed      # watch Edge
python run.py test api --env qa      # same tests against QA (needs .env)
```

The bundled stub (`tools/stub_sut.py`) mimics a Spring Boot service, plus an SMTP inbox for email imports. It serves:
- `/actuator/health`
- a REST resource with `problem+json` errors
- an async import API
- an XML export
- a SQLite table
- a server-rendered page
- an event feed

It exists so a new team member, or a PR build, gets a green run with no deployed environment. It is not a substitute for testing the real backend.

| Workflow | Trigger | Target | Steps |
| --- | --- | --- | --- |
| `ci.yml` | Every PR and push to main | Stub (local) | lint (incl. architecture check) → utest → dry-run → scaffold probe → smoke `-p 4` → upload `results/` |
| `acceptance.yml` | Nightly 02:47 IST, Mon–Fri | QA | regression `-p 4` → rerun failures once → upload |
| `acceptance.yml` | Manual (`workflow_dispatch`, pick env + suite) | dev / qa / staging | same |
| `acceptance.yml` | `repository_dispatch: backend-deployed` from the backend repo | env from payload | same, typically smoke |

- A shared composite action (`.github/actions/setup`) installs uv, Python 3.13, Node 22, the locked dependencies and the Browser library's node deps. Microsoft Edge ships on GitHub's Ubuntu runners and is installed only if missing.
- Each target is a GitHub *Environment* holding its own secrets; `staging` can require a reviewer before tests touch it.
- Every run writes a Markdown job summary (pass/fail counts plus the first line of each failure) and uploads the full Robot report, including every input file sent, as an artifact.
- The backend repo triggers acceptance after a deploy with one `gh api repos/<org>/<repo>/dispatches` step (snippet in the README). The test repo stays separate, but it still runs on every deploy.

## Corrections to the earlier repo list

The pasted list was a reasonable starting point. These points change what we actually adopt:

| Earlier list said | Correction | What we do |
| --- | --- | --- |
| Robocop + separate Robotidy formatter | Robotidy is deprecated; since Robocop 6 it is `robocop format` | Robocop 9.4 for both |
| `.robocop` config file | Robocop reads `[tool.robocop]` in pyproject.toml (`.robocop` is the legacy format) | pyproject only |
| `rpaframework` as the gold standard | It is Robocorp's RPA toolkit (process automation), not test automation, and is heavy | Not used; Browser + RequestsLibrary + DatabaseLibrary |
| Separate `resources/locators/` (YAML/py) | Indirection with no reuse | Locators in each page object's `*** Variables ***` |
| `libraries/` folder of loose `.py` files | Not installable, no typing or unit tests, path hacks | `src/qa_lib` package |
| Star counts | Stale; irrelevant to the architecture | Versions pinned from PyPI and `uv.lock` instead |
| Part 1 (transformers, Django, ...) | Good general Python reading, not Robot test architecture | Out of scope here |

What the list got right:
- Listener and pre-run modifier APIs as extension points
- PythonLibCore `DynamicCore`
- pabot for parallelism
- Browser over SeleniumLibrary for new work
- never putting locators or Python logic in test files

## Reference repositories and how we match them

The architecture was checked against 10 live repositories, cloned and read on 27 Nov 2026. The strongest references are the maintainers' own libraries and their acceptance suites, which are large, CI-tested Robot Framework projects. The community project repos are small or stale and were used only for comparison.

| Repo | Last commit | Why it matters |
| --- | --- | --- |
| [MarketSquare/robotframework-browser](https://github.com/MarketSquare/robotframework-browser) | 27 Nov 2026 | Primary reference: big pabot-run `atest/` suite, typed Python, uv, Ruff, mypy, Robocop |
| [robotframework/SeleniumLibrary](https://github.com/robotframework/SeleniumLibrary) | 12 Nov 2026 | `atest/run.py` single entry point, keyword components, plugin API |
| [MarketSquare/robotframework-robocop](https://github.com/MarketSquare/robotframework-robocop) | 22 Nov 2026 | Ruff `ALL`, mypy strict, uv.lock, official pre-commit hooks |
| [robotframework/PythonLibCore](https://github.com/robotframework/PythonLibCore) | 23 Nov 2026 | `DynamicCore` component pattern used by Browser and SeleniumLibrary |
| [mkorpela/pabot](https://github.com/mkorpela/pabot) | 11 Jun 2026 | PabotLib locks/value sets, `--ordering`, `--chunk`, `--shard` |
| [MarketSquare/robotframework-requests](https://github.com/MarketSquare/robotframework-requests) | 17 Dec 2025 | API `atests/` against a local Flask server; multipart upload tests |
| [robotcodedev/rbcn25-mastering-robotcode](https://github.com/robotcodedev/rbcn25-mastering-robotcode) | 18 Feb 2025 | `robot.toml` profiles, `robotcode analyze` in CI |
| [thays-manes/robot-framework](https://github.com/thays-manes/robot-framework) | 28 Oct 2026 | Closest community project: Browser + pabot + Ruff + Robocop, page objects and components |
| [MarketSquare/robotframework-browser-project-template](https://github.com/MarketSquare/robotframework-browser-project-template) | 15 Aug 2022 | Stale; uses the legacy `.robocop` file. Not followed |
| [robotframework/RobotDemo](https://github.com/robotframework/RobotDemo) | 24 Jan 2019 | Stale tutorial; only the keyword-, data- and Gherkin-style examples are still useful |

**Patterns the strong references share, and where we stand:**

| Pattern | Seen in | Our repo |
| --- | --- | --- |
| Keyword logic in a Python package, split into component classes (`DynamicCore`) | Browser (`Browser/keywords/`, 20+ files), SeleniumLibrary (`keywords/`, 14 files) | Matches: `src/qa_lib/keywords/` components |
| One Python entry point that starts the test server, runs pabot and merges results | Browser `tasks/testing.py`, SeleniumLibrary `atest/run.py` | Matches: `run.py` |
| Tests run against a local server shipped in the repo | Browser (test app), Requests (Flask), SeleniumLibrary (test server) | Matches: `tools/stub_sut.py` (HTTP + SMTP) |
| Root `__init__.robot` with suite setup and a default `Test Timeout` | Browser `atest/test/__init__.robot` | Adopted: `Test Timeout ${TEST_TIMEOUT}`, per environment |
| Tool versions recorded as report metadata | Browser root suite setup | Adopted: Python, Robot Framework, Browser, run id in every report |
| Lockfile for all transitive dependencies (uv.lock) + dependency groups | Browser, Robocop | Adopted: `uv.lock`, `[dependency-groups] dev`, CI uses `uv sync --locked` |
| Broad Ruff selection (Browser: C90, PL, PTH, DTZ, RET, T20...; Robocop: ALL) | Browser, Robocop | Adopted: 20 rule families; 15 findings fixed |
| Static analysis of `.robot` files in CI | RobotCode workshop (`robotcode analyze code`) | Adopted: 6th lint gate; it found a config-dependent `Library` import and a redundant import |
| Failures of known bugs excluded or tagged, not deleted | Browser (`known-bug-<browser>`, `not-implemented` excludes) | Adopted: `known-issue` tag via `--skiponfailure`, so the test stays visible as SKIP |
| `AGENTS.md` with rules for AI assistants | Browser | Adopted: short rule list at repo root |
| Reusable UI components shared by pages (header, menu) | thays-manes (`resources/components/`) | Add `features/<f>/pages/components/` (or `core/components/` if shared across features) when the real UI has shared widgets |
| PabotLib locks / value sets for truly shared resources | pabot docs, Browser (`pabot.PabotLib` in root init) | Documented rule; add when a shared account or sandbox appears |

**Deliberately different:**

- **Robot options in `pyproject.toml` `[tool.robot]`** instead of a separate `robot.toml`, so one file configures every tool. RobotCode reads either.
- **No `NormalizeAssignments` formatter config.** Browser still configures it, but Robocop 9 removed that formatter and silently ignores the setting. Consistency is enforced by the lint rule MISC04 instead.
- **Local pre-commit hooks** run the venv's pinned tools, rather than Robocop's official hooks, which install their own copy. That keeps local and CI versions identical.
- **Business-level suites.** The library repos test keywords, while we test a product, so we add a domain layer and a scenario catalogue they don't need.

## Production readiness

The architecture is production-grade. The repo becomes production-ready once the placeholders below are replaced with the real system's details. None of them change the architecture.

| Area | Status | What is still needed |
| --- | --- | --- |
| Structure, layering, Python standards, quality gates | Ready | — |
| Feature modules, manifests, architecture checker, scaffolder | Ready (each rule unit-tested; scaffold probed in CI) | Replace `@your-org/...` owners with real GitHub teams |
| Parallel execution and test-data isolation | Ready (verified at 8 processes) | — |
| CI workflows | Written, YAML-validated | First real run on GitHub; add branch protection requiring `CI` |
| Edge-only UI | Configured | First run on a machine or runner with Edge (could not be run in the build sandbox) |
| API contracts | Placeholder Orders API | Real endpoints, JSON schemas from the Spring Boot OpenAPI spec |
| Import formats | Placeholder XSD, XML template, Excel layout | Real XSD, template and Excel layout; anonymised real samples |
| Email ingest | SMTP adapter + local inbox | Real relay, mailbox address and SMTP secrets per environment |
| Environments | `local`, example `qa` | Real `dev` / `qa` / `staging` YAML and GitHub Environments with secrets |
| Messaging | HTTP stub feed + Kafka adapter | Confirm the broker; Kafka adapter is untested against a real broker |

## Adoption plan for the real backend

The scaffold's Orders domain is a placeholder. These steps swap it for the real service without changing the architecture.

- [ ] Create the GitHub repo from the scaffold; enable branch protection requiring the `CI` checks
- [ ] Email go-live:
  - add `email.smtp_host`, `smtp_port`, `starttls` and `to` (the ingest mailbox) per environment
  - add `SMTP_USER` / `SMTP_PASSWORD` as secrets
  - set `imports.timeout` to the mailbox poller's real interval
- [ ] Replace `order_import.xml.j2`, `order_import.xsd` and `order_import.xlsx` with the real import formats; move real anonymised files into `features/imports/data/samples/`
- [ ] Replace `tools/stub_sut.py` routes and the features' `data/schemas/` with the real API's contracts (export the OpenAPI spec from the Spring Boot app and derive JSON schemas from it)
- [ ] Model the real product as features: `python run.py new feature <name> --team <team> --endpoint ...` for each, then move the placeholder `orders` / `imports` / `auth` logic over or delete them
- [ ] Replace the `@your-org/...` owners in every `feature.yaml` and `[tool.qa] core_owners`, then `python run.py generate`
- [ ] Fill `config/environments/dev.yaml`, `qa.yaml`, `staging.yaml`; create matching GitHub Environments with secrets
- [ ] Confirm Microsoft Edge on every machine that runs UI tests (default on Windows; GitHub Ubuntu runners include it)
- [ ] Pick the messaging adapter (Kafka is implemented; add RabbitMQ/SQS behind the same `EventSource` protocol if needed)
- [ ] Add the `repository_dispatch` step to the backend repo's deploy workflow
- [ ] Agree the tag vocabulary (`smoke`, `regression`, `owner-*`, ticket ids) and the team's Robocop rule set in one review
- [ ] Decide on mypy vs ty after a two-week trial of ty in CI as a non-blocking job

Open question: which UI framework does the real front end use, and can the team add `data-testid` attributes? That decides how stable the page-object locators will be.
