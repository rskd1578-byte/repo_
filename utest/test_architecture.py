"""The architecture checker and scaffolder, tested against throw-away copies of this repo.

Each test breaks exactly one rule and asserts the checker names it, so a rule can never silently stop working.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from qa_tools import checks, generate, scaffold
from qa_tools.repo import Repo

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo_copy(tmp_path: Path) -> Path:
    for folder in ("core", "features", "tests", "config"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    (tmp_path / ".github").mkdir()
    shutil.copy(ROOT / ".github" / "CODEOWNERS", tmp_path / ".github" / "CODEOWNERS")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    return tmp_path


def problems(root: Path) -> str:
    return "\n".join(checks.run(root))


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not in {path}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def add_setting(path: Path, line: str) -> None:
    """Adds a Settings line (e.g. an import) right after the section header, whatever the column spacing."""
    edit(path, "*** Settings ***\n", f"*** Settings ***\n{line}\n")


def test_real_repo_passes() -> None:
    assert checks.run() == []


def test_copy_passes(repo_copy: Path) -> None:
    assert problems(repo_copy) == ""


def test_test_importing_private_adapter_is_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "tests/orders/api.robot", "features/orders/orders.resource", "features/orders/api.resource")
    assert "tests may import only a feature's public resource" in problems(repo_copy)


def test_test_using_other_feature_is_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "tests/orders/api.robot", "features/orders/orders.resource", "features/imports/imports.resource")
    assert "tests of 'orders' must not use feature 'imports'" in problems(repo_copy)


def test_undeclared_feature_dependency_is_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "features/imports/feature.yaml", "depends_on: [orders]", "depends_on: []")
    assert "does not list it in depends_on" in problems(repo_copy)


def test_dependency_cycle_is_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "features/auth/feature.yaml", "depends_on: []", "depends_on: [orders]")
    assert "dependency cycle" in problems(repo_copy)


def test_core_depending_on_feature_is_rejected(repo_copy: Path) -> None:
    add_setting(repo_copy / "core/setup.resource", "Resource    features/orders/orders.resource")
    assert "core must not depend on features" in problems(repo_copy)


def test_framework_library_in_use_case_layer_is_rejected(repo_copy: Path) -> None:
    add_setting(repo_copy / "features/orders/orders.resource", "Library    RequestsLibrary")
    assert "RequestsLibrary belongs in an adapter" in problems(repo_copy)


def test_browser_outside_core_is_rejected(repo_copy: Path) -> None:
    add_setting(repo_copy / "features/auth/pages/login_page.resource", "Library    Browser")
    assert "import Browser only in core/browser.resource" in problems(repo_copy)


def test_asserting_adapter_is_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "features/auth/pages/login_page.resource", "Get Login Error\n", "Login Error Should Be Shown\n")
    assert "adapter keyword 'Login Error Should Be Shown' asserts" in problems(repo_copy)


def test_invalid_manifest_is_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "features/orders/feature.yaml", 'owners: ["@your-org/orders-team"]', "owners: []")
    assert "owners" in problems(repo_copy)


def test_missing_feature_tags_are_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "tests/orders/__init__.robot", "owner-orders-team", "owner-someone-else")
    assert "must include 'owner-orders-team'" in problems(repo_copy)


def test_unused_dataset_case_is_rejected(repo_copy: Path) -> None:
    catalogue = repo_copy / "features/imports/data/datasets/order_imports.yaml"
    catalogue.write_text(catalogue.read_text() + "\nforgotten_case:\n  orders: []\n  expect: {status: REJECTED}\n")
    assert "case 'forgotten_case' is not used" in problems(repo_copy)


def test_stalegenerated_files_are_rejected(repo_copy: Path) -> None:
    edit(repo_copy / "features/orders/feature.yaml", "  - {method: POST, path: /api/orders}\n", "")
    assert "out of date, run `python run.py generate`" in problems(repo_copy)


def test_inverted_pyramid_is_rejected(repo_copy: Path) -> None:
    ui = repo_copy / "tests/auth/sign_in.robot"
    extra = "".join(f"\nExtra UI Test {i}\n    User Signs In\n" for i in range(30))
    ui.write_text(ui.read_text() + extra)
    assert "test pyramid inverted" in problems(repo_copy)


def test_scaffolded_feature_passes_every_check(repo_copy: Path) -> None:
    created = scaffold.new_feature(
        Repo(repo_copy),
        "invoices",
        team="billing-team",
        owners=["@your-org/billing-team"],
        endpoints=["GET /api/invoices/{invoice_id}", "POST /api/invoices"],
        depends_on=["orders"],
    )
    names = {p.relative_to(repo_copy).as_posix() for p in created}
    assert {
        "features/invoices/feature.yaml",
        "tests/invoices/api.robot",
        "tests/generated/standard_api.robot",
    } <= names
    assert "GET Invoices By Invoice Id" in (repo_copy / "features/invoices/api.resource").read_text()
    assert problems(repo_copy) == ""
    scaffold.new_ui_suite(Repo(repo_copy), "invoices", "invoice_list", "/invoices")
    assert problems(repo_copy) == ""


def test_scaffold_refuses_bad_input(repo_copy: Path) -> None:
    repo = Repo(repo_copy)
    with pytest.raises(scaffold.ScaffoldError, match="already exists"):
        scaffold.new_feature(repo, "orders", team="t", owners=["@o/t"], endpoints=["GET /x"], depends_on=[])
    with pytest.raises(scaffold.ScaffoldError, match="snake_case"):
        scaffold.new_feature(repo, "Bad-Name", team="t", owners=["@o/t"], endpoints=["GET /x"], depends_on=[])
    with pytest.raises(scaffold.ScaffoldError, match="Unknown features"):
        scaffold.new_feature(repo, "x", team="t", owners=["@o/t"], endpoints=["GET /x"], depends_on=["nope"])


def testgenerated_files_match_manifests() -> None:
    assert generate.write_all(Repo()) == []
