"""Robot Framework variable file: the ONLY place environment config enters the suites.

Usage:  robot --variablefile config/variables.py:<env> ...
        (run.py passes this for you; <env> defaults to "local")

Non-secret settings come from config/environments/<env>.yaml.
Secrets come from environment variables only (.env locally, GitHub Secrets in CI).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
ENV_DIR = Path(__file__).resolve().parent / "environments"

# name in YAML/robot -> environment variable
SECRETS = {
    "APP_USER": "APP_USER",
    "APP_PASSWORD": "APP_PASSWORD",
    "DB_USER": "DB_USER",
    "DB_PASSWORD": "DB_PASSWORD",
}


def _load(env: str) -> dict:
    path = ENV_DIR / f"{env}.yaml"
    if not path.exists():
        available = ", ".join(sorted(p.stem for p in ENV_DIR.glob("*.yaml")))
        raise RuntimeError(f"Unknown environment '{env}'. Available: {available}")
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    validate(cfg, path.name)
    return cfg


def validate(cfg: dict, source: str) -> None:
    """Fail fast with every problem listed, instead of a KeyError deep inside a test run."""
    schema = json.loads((ROOT / "config" / "environment.schema.json").read_text(encoding="utf-8"))
    errors = [
        f"  {'.'.join(map(str, e.path)) or '<root>'}: {e.message}"
        for e in Draft202012Validator(schema).iter_errors(cfg)
    ]
    if errors:
        raise RuntimeError(f"Invalid environment config {source}:\n" + "\n".join(errors))


def get_variables(env: str = "local") -> dict:
    cfg = _load(env)
    db = dict(cfg.get("db", {}))
    if db.get("module") == "sqlite3":
        db["database"] = str(ROOT / db["database"])  # make relative paths repo-rooted

    variables = {
        "ENV": env,
        "TEST_TIMEOUT": cfg.get("test_timeout", "2 minutes"),
        "ROOT": str(ROOT),
        "FEATURES_DIR": str(ROOT / "features"),
        "API": cfg.get("api", {}),
        "UI": cfg.get("ui", {}),
        "DB": db,
        "MESSAGING": cfg.get("messaging", {}),
        "IMPORTS": cfg.get("imports", {"timeout": "30s", "poll_interval": "1s"}),
        "EMAIL": cfg.get("email", {}),
    }
    for robot_name, env_name in SECRETS.items():
        # Missing secrets become empty strings; keywords that need them fail with a clear message.
        variables[robot_name] = os.environ.get(env_name, "")
    # Allow one-off overrides without editing YAML, e.g. UI_HEADLESS=false python run.py ui
    if os.environ.get("UI_CHANNEL"):
        variables["UI"]["channel"] = os.environ["UI_CHANNEL"]
    if "UI_HEADLESS" in os.environ:
        variables["UI"]["headless"] = os.environ["UI_HEADLESS"].lower() == "true"
    return variables
