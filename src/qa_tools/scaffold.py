"""Generators for new features and suites (like HA's `script.scaffold`, Django's `startapp`, Scrapy's `genspider`).

Everything generated passes `python run.py lint` and `check` immediately; new tests are tagged `wip`
(excluded by default) until a developer makes them pass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from qa_tools import generate
from qa_tools.repo import Repo

TEMPLATES = Path(__file__).parent / "templates"
NAME = re.compile(r"^[a-z][a-z0-9_]*$")


class ScaffoldError(Exception):
    pass


@dataclass
class EndpointSpec:
    method: str
    path: str

    @property
    def params(self) -> list[str]:
        return re.findall(r"\{([a-z_]+)\}", self.path)

    @property
    def robot_path(self) -> str:
        return re.sub(r"\{([a-z_]+)\}", r"${\1}", self.path)

    @property
    def keyword(self) -> str:
        words = [s for s in self.path.strip("/").split("/") if s and s != "api" and not s.startswith("{")]
        name = " ".join(w.replace("-", " ").replace("_", " ").title() for w in words) or "Root"
        by = " And ".join(p.replace("_", " ").title() for p in self.params)
        return f"{self.method} {name}" + (f" By {by}" if by else "")


def _env() -> Environment:
    # Templates produce Robot Framework and YAML source, not HTML: HTML escaping would corrupt them.
    return Environment(  # noqa: S701
        loader=FileSystemLoader(TEMPLATES), undefined=StrictUndefined, keep_trailing_newline=True
    )


def _write(path: Path, content: str) -> Path:
    if path.exists():
        raise ScaffoldError(f"{path} already exists; refusing to overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def parse_endpoint(text: str) -> EndpointSpec:
    method, _, path = text.strip().partition(" ")
    if method.upper() not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or not path.startswith("/"):
        raise ScaffoldError(f"Endpoint '{text}' must look like 'GET /api/things/{{id}}'")
    return EndpointSpec(method.upper(), path.strip())


def new_feature(
    repo: Repo,
    name: str,
    *,
    team: str,
    owners: list[str],
    endpoints: list[str],
    depends_on: list[str],
    description: str = "",
) -> list[Path]:
    """features/<name>/ (manifest, public resource, service object) + tests/<name>/ (init + api suite)."""
    if not NAME.match(name):
        raise ScaffoldError(f"Feature name '{name}' must be snake_case, e.g. 'invoices'")
    if name in repo.features:
        raise ScaffoldError(f"Feature '{name}' already exists")
    unknown = [d for d in depends_on if d not in repo.features]
    if unknown:
        raise ScaffoldError(f"Unknown features in --depends-on: {', '.join(unknown)}")
    specs = [parse_endpoint(e) for e in endpoints]
    if not specs:
        raise ScaffoldError("Give at least one --endpoint, e.g. --endpoint 'GET /api/invoices'")
    first = next((s for s in specs if s.method == "GET"), None)
    if first is None:
        raise ScaffoldError("Give at least one GET endpoint (the starter test reads it)")
    title = name.replace("_", " ").title()
    ctx = {
        "name": name,
        "title": title,
        "team": team,
        "owners": owners,
        "depends_on": depends_on,
        "description": description or f"{title} (describe what this feature does)",
        "endpoints": specs,
        "first_keyword": "    ".join([first.keyword, *["any-id" for _ in first.params]]),
    }
    env = _env()
    feature_dir, tests_dir = repo.root / "features" / name, repo.root / "tests" / name
    created = [
        _write(feature_dir / "feature.yaml", env.get_template("feature/feature.yaml.j2").render(ctx)),
        _write(feature_dir / f"{name}.resource", env.get_template("feature/public.resource.j2").render(ctx)),
        _write(feature_dir / "api.resource", env.get_template("feature/api.resource.j2").render(ctx)),
        _write(tests_dir / "__init__.robot", env.get_template("feature/tests_init.robot.j2").render(ctx)),
        _write(
            tests_dir / "api.robot",
            env.get_template("suite/api.robot.j2").render(feature=name, title=title, feature_title=title),
        ),
    ]
    created += generate.write_all(Repo(repo.root))
    return created


def new_ui_suite(repo: Repo, feature: str, page: str, url: str) -> list[Path]:
    """Page object + public use case + ui suite for an existing feature."""
    if feature not in repo.features:
        raise ScaffoldError(f"Unknown feature '{feature}'. Create it first: python run.py new feature {feature} ...")
    if not NAME.match(page):
        raise ScaffoldError(f"Page name '{page}' must be snake_case, e.g. 'invoice_list'")
    title = page.replace("_", " ").title()
    env = _env()
    ctx = {"feature": feature, "title": title, "const": page.upper(), "url": url}
    created = [
        _write(
            repo.root / "features" / feature / "pages" / f"{page}_page.resource",
            env.get_template("suite/page.resource.j2").render(ctx),
        ),
        _write(repo.root / "tests" / feature / f"{page}_ui.robot", env.get_template("suite/ui.robot.j2").render(ctx)),
    ]
    public = repo.root / repo.features[feature].public_resource
    text = public.read_text(encoding="utf-8")
    import_line = f"Resource            features/{feature}/pages/{page}_page.resource\n"
    settings_end = text.index("\n\n\n*** Keywords ***")
    text = text[: settings_end + 1] + import_line + text[settings_end + 1 :]
    text = text.rstrip("\n") + (
        f"\n\n{title} Page Should Show Its Title\n"
        f"    [Documentation]    Starter use case: replace with what users actually do on this page.\n"
        f"    Open {title} Page\n"
        f"    ${{title}} =    Get {title} Page Title\n"
        f"    Should Not Be Empty    ${{title}}\n"
    )
    public.write_text(text, encoding="utf-8")
    return [*created, public]
