"""Read-only model of the repository: features, their manifests, and what every Robot file imports."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from robot.api import get_model, get_resource_model
from robot.parsing.model.statements import KeywordName, LibraryImport, ResourceImport, TestTags

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_SCHEMA = ROOT / "config" / "feature.schema.json"

# Libraries that talk to the outside world. Only adapters may import them (Clean Architecture's
# "frameworks & drivers" ring); use-case resources and tests never do.
FRAMEWORK_LIBRARIES = frozenset({"Browser", "RequestsLibrary", "DatabaseLibrary"})


@dataclass(frozen=True)
class Endpoint:
    method: str
    path: str


@dataclass
class Feature:
    name: str
    dir: Path
    manifest: dict[str, Any]

    @property
    def team(self) -> str:
        return str(self.manifest.get("team", ""))

    @property
    def owners(self) -> list[str]:
        return list(self.manifest.get("owners", []))

    @property
    def depends_on(self) -> list[str]:
        return list(self.manifest.get("depends_on", []))

    @property
    def endpoints(self) -> list[Endpoint]:
        return [Endpoint(e["method"].upper(), e["path"]) for e in self.manifest.get("endpoints", [])]

    @property
    def public_resource(self) -> str:
        """Import path of the feature's public resource, as written in Robot files."""
        return f"features/{self.name}/{self.name}.resource"

    @property
    def tags(self) -> list[str]:
        return [f"feature-{self.name}", f"owner-{self.team}"]


@dataclass
class RobotFile:
    path: Path
    root: Path = ROOT
    resources: list[str] = field(default_factory=list)
    libraries: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    test_tags: list[str] = field(default_factory=list)

    @property
    def rel(self) -> str:
        return self.path.relative_to(self.root).as_posix()


class Repo:
    def __init__(self, root: Path = ROOT) -> None:
        self.root = root

    # ------------------------------------------------------------------ features
    @cached_property
    def features(self) -> dict[str, Feature]:
        found = {}
        for manifest in sorted((self.root / "features").glob("*/feature.yaml")):
            data = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
            found[manifest.parent.name] = Feature(manifest.parent.name, manifest.parent, data)
        return found

    def feature_dirs(self) -> list[Path]:
        return sorted(p for p in (self.root / "features").iterdir() if p.is_dir() and not p.name.startswith("_"))

    def manifest_errors(self, feature: Feature) -> list[str]:
        schema = json.loads(MANIFEST_SCHEMA.read_text(encoding="utf-8"))
        return [
            f"{'.'.join(map(str, e.path)) or '<root>'}: {e.message}"
            for e in Draft202012Validator(schema).iter_errors(feature.manifest)
        ]

    # ------------------------------------------------------------------ robot files
    @cached_property
    def robot_files(self) -> list[RobotFile]:
        files = []
        for folder in ("core", "features", "tests"):
            for path in sorted((self.root / folder).rglob("*")):
                if path.suffix in {".robot", ".resource"}:
                    files.append(self.parse(path, self.root))
        return files

    @staticmethod
    def parse(path: Path, root: Path = ROOT) -> RobotFile:
        model = get_resource_model(path) if path.suffix == ".resource" else get_model(path)
        info = RobotFile(path, root)
        for section in model.sections:
            for node in section.body:
                if isinstance(node, ResourceImport):
                    info.resources.append(str(node.name))
                elif isinstance(node, LibraryImport):
                    info.libraries.append(str(node.name))
                elif isinstance(node, TestTags):
                    info.test_tags.extend(node.values)
                elif type(node).__name__ == "Keyword":
                    header = node.header
                    if isinstance(header, KeywordName):
                        info.keywords.append(str(header.name))
        return info

    # ------------------------------------------------------------------ settings
    @cached_property
    def settings(self) -> dict[str, Any]:
        pyproject = tomllib.loads((self.root / "pyproject.toml").read_text(encoding="utf-8"))
        return dict(pyproject.get("tool", {}).get("qa", {}))
