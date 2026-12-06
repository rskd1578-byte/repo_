"""Architecture checks: the repo's rules, enforced in CI instead of in code review.

Modelled on Home Assistant's hassfest, Django's system-check framework and transformers' utils/check_*.py.
Each check returns a list of problems; `python run.py check` prints them and fails if there are any.

The rules implement Clean Architecture's Dependency Rule ("source code dependencies point only inward")
for an acceptance-test codebase:

    tests (specifications)  ->  features/<f>/<f>.resource (use cases)
        ->  features/<f>/{api,db}.resource, pages/ (interface adapters)
        ->  core/ + libraries (frameworks & drivers)
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import yaml
from robot.api import TestSuiteBuilder

from qa_tools import generate
from qa_tools.repo import FRAMEWORK_LIBRARIES, Repo, RobotFile

Check = Callable[[Repo], list[str]]
ALLOWED_TEST_LIBRARIES = frozenset({"Collections", "String", "DateTime"})
SPECIAL_TEST_DIRS = {"journeys", "generated"}
ADAPTER_FILE = re.compile(r"^(core/[^/]+|features/[^/]+/(api|db)\.resource|features/[^/]+/pages/.+)$")


def check_manifests(repo: Repo) -> list[str]:
    """Every feature folder has a valid feature.yaml whose name matches, and a public resource."""
    problems = []
    for folder in repo.feature_dirs():
        if folder.name not in repo.features:
            problems.append(f"features/{folder.name}/: missing feature.yaml")
            continue
        feature = repo.features[folder.name]
        problems += [f"features/{feature.name}/feature.yaml: {e}" for e in repo.manifest_errors(feature)]
        if feature.manifest.get("name") != feature.name:
            problems.append(f"features/{feature.name}/feature.yaml: name must be '{feature.name}' (the folder name)")
        if not (repo.root / feature.public_resource).exists():
            problems.append(f"{feature.public_resource}: missing (every feature exposes one public resource)")
        problems += [
            f"features/{feature.name}/feature.yaml: depends_on unknown feature '{d}'"
            for d in feature.depends_on
            if d not in repo.features
        ]
    return problems


def check_acyclic_dependencies(repo: Repo) -> list[str]:
    """Acyclic Dependencies Principle: features may not depend on each other in a cycle."""
    problems: list[str] = []

    def visit(name: str, path: list[str]) -> None:
        if name in path:
            problems.append("dependency cycle: " + " -> ".join([*path[path.index(name) :], name]))
            return
        feature = repo.features.get(name)
        for dep in feature.depends_on if feature else []:
            visit(dep, [*path, name])

    for name in repo.features:
        visit(name, [])
    return sorted(set(problems))


def check_tests_mirror_features(repo: Repo) -> list[str]:
    """tests/<f>/ exists for every feature, carries the manifest's tags, and nothing else lives in tests/."""
    problems = []
    for folder in sorted(p for p in (repo.root / "tests").iterdir() if p.is_dir()):
        if folder.name not in repo.features and folder.name not in SPECIAL_TEST_DIRS:
            problems.append(f"tests/{folder.name}/: no feature '{folder.name}' (tests mirror features/)")
    for feature in repo.features.values():
        init = repo.root / "tests" / feature.name / "__init__.robot"
        if not init.exists():
            problems.append(f"tests/{feature.name}/__init__.robot: missing")
            continue
        tags = set(repo.parse(init).test_tags)
        problems += [
            f"{init.relative_to(repo.root)}: Test Tags must include '{t}'" for t in feature.tags if t not in tags
        ]
    return problems


def _feature_of(file: RobotFile) -> str | None:
    parts = file.rel.split("/")
    return parts[1] if parts[0] in {"features", "tests"} and len(parts) > 2 else None


def _test_import_problem(public: set[str], feature: str | None, res: str, target: str | None) -> str | None:
    if feature == "generated":
        return None if res == "core/standard_checks.resource" else "generated suites use only core/standard_checks"
    if target and res not in public:
        return f"tests may import only a feature's public resource, not {res}"
    if target and feature not in (None, "journeys") and target != feature:
        return f"tests of '{feature}' must not use feature '{target}' (cross-feature flows go in journeys/)"
    return None


def _feature_import_problem(repo: Repo, public: set[str], feature: str | None, res: str, target: str) -> str | None:
    if res not in public:
        return f"may not import another feature's private file {res}"
    if feature in repo.features and target not in repo.features[feature].depends_on:
        return f"uses '{target}' but features/{feature}/feature.yaml does not list it in depends_on"
    return None


def _import_problem(repo: Repo, file: RobotFile, res: str) -> str | None:
    """Why ``file`` may not import resource ``res``, or None when the import follows the rules."""
    public = {f.public_resource for f in repo.features.values()}
    top, feature = file.rel.split("/")[0], _feature_of(file)
    target = res.split("/")[1] if res.startswith("features/") else None
    if res == "core/standard_checks.resource" and feature != "generated":
        return "core/standard_checks.resource is for generated suites only"
    if top == "core":
        return f"core must not depend on features ({res})" if target else None
    if top == "tests":
        return _test_import_problem(public, feature, res, target)
    if target and target != feature:
        return _feature_import_problem(repo, public, feature, res, target)
    return None


def check_dependency_rule(repo: Repo) -> list[str]:
    """Who may import what (Clean Architecture's Dependency Rule + feature boundaries)."""
    return [
        f"{file.rel}: {problem}"
        for file in repo.robot_files
        for res in file.resources
        if (problem := _import_problem(repo, file, res))
    ]


def check_framework_libraries(repo: Repo) -> list[str]:
    """Browser/RequestsLibrary/DatabaseLibrary only in adapters; Browser only in core/browser.resource."""
    problems = []
    for file in repo.robot_files:
        for lib in file.libraries:
            name = lib.split()[0]
            if name == "Browser" and file.rel != "core/browser.resource":
                problems.append(f"{file.rel}: import Browser only in core/browser.resource (use its keywords)")
            elif name in FRAMEWORK_LIBRARIES and not ADAPTER_FILE.match(file.rel):
                problems.append(f"{file.rel}: {name} belongs in an adapter (api/db resource, page object or core)")
            elif (
                file.rel.startswith("tests/") and name not in ALLOWED_TEST_LIBRARIES and name not in FRAMEWORK_LIBRARIES
            ):
                problems.append(f"{file.rel}: tests should not import library {name}; add a keyword to the feature")
    return problems


def check_adapters_do_not_assert(repo: Repo) -> list[str]:
    """Adapters return state; outcomes are asserted in the domain layer (Fowler, PageObject)."""
    return [
        f"{file.rel}: adapter keyword '{kw}' asserts; return the value and assert in the feature's public resource"
        for file in repo.robot_files
        if ADAPTER_FILE.match(file.rel) and file.rel.startswith("features/")
        for kw in file.keywords
        if " should " in f" {kw.lower()} "
    ]


def check_datasets_are_used(repo: Repo) -> list[str]:
    """Every scenario in a catalogue is run by at least one test (no dead test data)."""
    texts = "\n".join(p.read_text(encoding="utf-8") for p in (repo.root / "tests").rglob("*.robot"))
    texts += "\n".join(p.read_text(encoding="utf-8") for p in (repo.root / "features").rglob("*.resource"))
    problems = []
    for catalogue in sorted((repo.root / "features").glob("*/data/datasets/*.yaml")):
        for case in yaml.safe_load(catalogue.read_text(encoding="utf-8")) or {}:
            if not re.search(rf"\b{re.escape(case)}\b", texts):
                problems.append(f"{catalogue.relative_to(repo.root)}: case '{case}' is not used by any test")
    return problems


def checkgenerated_files(repo: Repo) -> list[str]:
    return [
        f"{path.relative_to(repo.root)}: out of date, run `python run.py generate`"
        for path, content in generate.outputs(repo).items()
        if not path.exists() or path.read_text(encoding="utf-8") != content
    ]


def layer_counts(repo: Repo) -> dict[str, int]:
    suite = TestSuiteBuilder(included_extensions=("robot",)).build(str(repo.root / "tests"))
    counts = dict.fromkeys(("api", "db", "files", "ui", "e2e"), 0)
    for test in suite.all_tests:
        for layer in counts:
            if layer in test.tags:
                counts[layer] += 1
    return counts


def check_test_pyramid(repo: Repo) -> list[str]:
    """Test pyramid (Cohn / Fowler): broad-stack tests (ui + e2e) must stay fewer than service-level ones."""
    counts = layer_counts(repo)
    broad, service = counts["ui"] + counts["e2e"], counts["api"] + counts["db"] + counts["files"]
    if broad > service:
        return [f"test pyramid inverted: {broad} ui/e2e tests vs {service} api/db/files tests ({counts})"]
    return []


CHECKS: list[Check] = [
    check_manifests,
    check_acyclic_dependencies,
    check_tests_mirror_features,
    check_dependency_rule,
    check_framework_libraries,
    check_adapters_do_not_assert,
    check_datasets_are_used,
    checkgenerated_files,
    check_test_pyramid,
]


def run(root: Path | None = None) -> list[str]:
    repo = Repo(root) if root else Repo()
    problems: list[str] = []
    for check in CHECKS:
        problems += [f"[{check.__name__.removeprefix('check_')}] {p}" for p in check(repo)]
    return problems
