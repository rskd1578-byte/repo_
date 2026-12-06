#!/usr/bin/env python3
"""Single entry point for running everything, locally and in CI (CI calls exactly these commands).

    python run.py setup                      # install deps + Playwright browsers (once)
    python run.py test smoke                 # smoke tests against the local stub
    python run.py test api --env qa          # API tests against QA
    python run.py test regression -p 4       # parallel with pabot
    python run.py test ui --headed           # watch the browser
    python run.py test all --dryrun          # syntax/keyword check, no execution
    python run.py test api -i JIRA-123       # extra tag filter
    python run.py test regression -f imports # one feature's tests
    python run.py lint | check | generate | format | utest | stub
    python run.py new feature invoices --team billing-team --endpoint "GET /api/invoices/{id}"
    python run.py new ui invoices invoice_list --url /invoices

Cross-platform (Windows/macOS/Linux), standard library only.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import socket
import subprocess
import sys
import time
import tomllib
import urllib.request
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
STUB_PORT = 8765
STUB_SMTP_PORT = 8025

# suite name -> tags to include (tags are set per folder in tests/<layer>/__init__.robot)
SUITES = {
    "smoke": ["smoke"],
    "regression": ["regression"],
    "api": ["api"],
    "ui": ["ui"],
    "db": ["db"],
    "files": ["files"],
    "e2e": ["e2e"],
    "security": ["security"],
    "all": [],
}


def robot_options(env: str) -> list[str]:
    """Translate [tool.robot] (+ the env's profile) in pyproject.toml into robot/pabot CLI options.

    pyproject.toml stays the single source of truth for the IDE (RobotCode), `robotcode robot`, and this runner.
    """
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["robot"]
    profile = cfg.get("profiles", {}).get(env, {})
    for key, value in profile.get("env", {}).items():
        os.environ.setdefault(key, str(value))  # .env and CI secrets win

    opts: list[str] = []
    for path in cfg.get("python-path", []):
        opts += ["--pythonpath", path]
    for name, listener_args in cfg.get("listeners", {}).items():
        opts += ["--listener", ":".join([name, *listener_args])]
    simple = {"log-level": "--loglevel", "xunit": "--xunit"}
    opts += [arg for key, flag in simple.items() if key in cfg for arg in (flag, str(cfg[key]))]
    for tag in cfg.get("excludes", []):
        opts += ["--exclude", tag]
    for tag in cfg.get("skip-on-failure", []):
        opts += ["--skiponfailure", tag]
    for pattern in cfg.get("tag-stat-exclude", []):
        opts += ["--tagstatexclude", pattern]
    for varfile in profile.get("variable-files", [f"config/variables.py:{env}"]):
        opts += ["--variablefile", varfile]
    return opts


def version_metadata() -> list[str]:
    """Tool versions in the report header, so any result can be reproduced (as Browser's own atests do)."""
    opts = ["--metadata", f"Python:{sys.version.split()[0]}"]
    for label, package in [("Robot Framework", "robotframework"), ("Browser", "robotframework-browser")]:
        with contextlib.suppress(PackageNotFoundError):
            opts += ["--metadata", f"{label}:{version(package)}"]
    return opts


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader. Real environment variables (e.g. CI secrets) always win."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def sh(cmd: list[str]) -> int:
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


# ------------------------------------------------------------------------------ stub SUT
def _port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_stub() -> subprocess.Popen | None:
    if _port_open(STUB_PORT):
        print(f"stub already running on :{STUB_PORT}, reusing it")
        return None
    RESULTS.mkdir(exist_ok=True)
    proc = subprocess.Popen(
        [
            sys.executable,
            "tools/stub_sut.py",
            "--port",
            str(STUB_PORT),
            "--smtp-port",
            str(STUB_SMTP_PORT),
            "--db",
            "results/stub.db",
        ],
        cwd=ROOT,
    )
    for _ in range(50):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{STUB_PORT}/actuator/health", timeout=0.5)
        except OSError:
            time.sleep(0.1)
        else:
            return proc
    proc.terminate()
    raise SystemExit("stub SUT did not start")


# ------------------------------------------------------------------------------ commands
def selection_options(args: argparse.Namespace) -> list[str]:
    """Tag filters that NARROW the selection: suite AND every -i tag AND (any of the -f features).

    Robot ORs repeated --include options, so filters are combined into AND patterns here.
    """
    required = [*SUITES[args.suite], *(args.include or [])]
    features: list[str | None] = [f"feature-{f}" for f in args.feature or []] or [None]
    opts: list[str] = []
    for feature in features:
        parts = [*required, *([feature] if feature else [])]
        if parts:
            opts += ["--include", "AND".join(parts)]
    for tag in args.exclude or []:
        opts += ["--exclude", tag]
    return [*opts, "--dryrun"] if args.dryrun else opts


def runner_command(robot_opts: list[str], parallel: int) -> list[str]:
    """Plain robot for 1 process, pabot (suite-level split) for more."""
    if parallel <= 1:
        return [sys.executable, "-m", "robot", *robot_opts, "tests"]
    pabot = ["--processes", str(parallel), "--artifacts", "png,zip", "--artifactsinsubfolders"]
    return [sys.executable, "-m", "pabot.pabot", *pabot, *robot_opts, "tests"]


def cmd_test(args: argparse.Namespace) -> int:
    load_dotenv()
    # One id for the whole run, inherited by every pabot process: prefixes all generated test data.
    gh_run = os.environ.get("GITHUB_RUN_ID")
    os.environ.setdefault("QA_RUN_ID", f"gh{gh_run}" if gh_run else time.strftime("%m%d%H%M%S"))
    if args.headed:
        os.environ["UI_HEADLESS"] = "false"

    outdir = RESULTS / f"{args.suite}-{args.env}"
    if outdir.exists() and not args.rerun_failed:
        shutil.rmtree(outdir)  # never mix artefacts from two runs
    robot_opts = [
        *robot_options(args.env),
        *version_metadata(),
        "--outputdir",
        str(outdir),
        "--name",
        f"{args.suite} @ {args.env}",
        "--metadata",
        f"Environment:{args.env}",
        "--metadata",
        f"Run id:{os.environ['QA_RUN_ID']}",
    ]
    robot_opts += selection_options(args)
    rerun = args.rerun_failed and (outdir / "output.xml").exists()
    if rerun and _failed_count(outdir / "output.xml") == 0:
        print("Nothing to re-run: previous run had no failures.")
        return 0
    if rerun:
        robot_opts += ["--rerunfailed", str(outdir / "output.xml"), "--output", "rerun.xml"]

    cmd = runner_command(robot_opts, parallel=args.parallel if not (args.dryrun or rerun) else 1)

    stub = start_stub() if args.env == "local" and not args.dryrun else None
    try:
        rc = sh(cmd)
    finally:
        if stub:
            stub.terminate()
    if rerun:  # merge the re-run into the original results so the report shows the final state
        rc = sh(
            [
                sys.executable,
                "-m",
                "robot.rebot",
                "--outputdir",
                str(outdir),
                "--output",
                "output.xml",
                "--merge",
                str(outdir / "output.xml"),
                str(outdir / "rerun.xml"),
            ]
        )
    write_job_summary(outdir / "output.xml")
    print(f"\nReport: {outdir / 'report.html'}")
    return rc


def _failed_count(output_xml: Path) -> int:
    from robot.api import ExecutionResult  # noqa: PLC0415 - run.py must start before deps are installed

    return int(ExecutionResult(str(output_xml)).statistics.total.failed)


def write_job_summary(output_xml: Path) -> None:
    """Markdown summary for the GitHub Actions run page (no-op locally). Works for robot and pabot output."""
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if not target or not output_xml.exists():
        return
    from robot.api import ExecutionResult  # noqa: PLC0415 - run.py must start before deps are installed

    result = ExecutionResult(str(output_xml))
    failed = [
        f"- ❌ `{t.full_name}`: {(t.message.splitlines() or [''])[0][:200]}"
        for t in result.suite.all_tests
        if t.status == "FAIL"
    ]
    stats = result.statistics.total
    lines = [
        f"### {result.suite.name}",
        f"**PASS {stats.passed} · FAIL {stats.failed} · SKIP {stats.skipped}**",
        "",
        *failed[:30],
    ]
    with Path(target).open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n\n")


ROBOT_SOURCES = ["tests", "features", "core"]


def cmd_lint(_args: argparse.Namespace) -> int:
    """Every static gate CI runs, in the same order. Fails on the first broken gate."""
    gates = [
        ["robocop", "check", *ROBOT_SOURCES],  # Robot lint
        ["robocop", "format", "--check", "--diff", *ROBOT_SOURCES],  # Robot formatting (former Robotidy)
        ["robotcode", "-p", "local", "analyze", "code"],  # unresolved keywords/imports/variables, statically
        ["ruff", "check", "."],  # Python lint (incl. security rules)
        ["ruff", "format", "--check", "."],  # Python formatting
        ["mypy"],  # Python types (strict, config in pyproject)
    ]
    for gate in gates:
        if rc := sh(_tool(gate)):
            return rc
    return cmd_check(_args)  # architecture rules last: they assume the files parse


def cmd_check(_args: argparse.Namespace) -> int:
    """Architecture rules (dependency rule, feature boundaries, manifests, generated files, test pyramid)."""
    from qa_tools import checks  # noqa: PLC0415 - dev tooling, only loaded for this command
    from qa_tools.repo import Repo  # noqa: PLC0415

    print("$ python run.py check")
    problems = checks.run()
    for problem in problems:
        print(f"  {problem}")
    counts = checks.layer_counts(Repo())
    print(f"Test pyramid: {counts}")
    print(f"{len(problems)} architecture problem(s)" if problems else "Architecture checks passed.")
    return 1 if problems else 0


def cmd_generate(_args: argparse.Namespace) -> int:
    """Regenerate files derived from feature manifests (CODEOWNERS, standard API suite)."""
    from qa_tools import generate  # noqa: PLC0415
    from qa_tools.repo import Repo  # noqa: PLC0415

    changed = generate.write_all(Repo())
    for path in changed:
        print(f"updated {path.relative_to(ROOT)}")
    print("Generated files are up to date." if not changed else f"{len(changed)} file(s) regenerated.")
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    """Scaffold a feature or a UI suite; everything created passes lint and check."""
    from qa_tools import scaffold  # noqa: PLC0415
    from qa_tools.repo import Repo  # noqa: PLC0415

    try:
        if args.kind == "feature":
            created = scaffold.new_feature(
                Repo(),
                args.name,
                team=args.team,
                owners=args.owner or [f"@your-org/{args.team}"],
                endpoints=args.endpoint or [],
                depends_on=args.depends_on or [],
                description=args.description or "",
            )
        else:
            created = scaffold.new_ui_suite(Repo(), args.feature, args.name, args.url)
    except scaffold.ScaffoldError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for path in created:
        print(f"created/updated {path.relative_to(ROOT)}")
    sh(_tool(["robocop", "format", *ROBOT_SOURCES]))
    print("Next: implement the starter keyword, run `python run.py test all -i wip`, then remove the wip tag.")
    return 0


def _tool(cmd: list[str]) -> list[str]:
    """Run a tool from this venv. robotcode has no `python -m` entry point, so use its script."""
    if cmd[0] == "robotcode":
        script = Path(sys.executable).parent / ("robotcode.exe" if os.name == "nt" else "robotcode")
        return [str(script), *cmd[1:]]
    return [sys.executable, "-m", *cmd]


def cmd_format(_args: argparse.Namespace) -> int:
    """Auto-fix everything that can be auto-fixed."""
    for cmd in (["robocop", "format", *ROBOT_SOURCES], ["ruff", "check", "--fix", "."], ["ruff", "format", "."]):
        sh([sys.executable, "-m", *cmd])
    return 0


def cmd_utest(_args: argparse.Namespace) -> int:
    return sh([sys.executable, "-m", "pytest", "-q"])


def cmd_stub(_args: argparse.Namespace) -> int:
    return sh(
        [
            sys.executable,
            "tools/stub_sut.py",
            "--port",
            str(STUB_PORT),
            "--smtp-port",
            str(STUB_SMTP_PORT),
            "--db",
            "results/stub.db",
        ]
    )


def _uv() -> list[str]:
    """uv on PATH, else `python -m uv`, installing it with pip on first use."""
    if exe := shutil.which("uv"):
        return [exe]
    probe = subprocess.run([sys.executable, "-m", "uv", "--version"], capture_output=True, check=False)
    if probe.returncode != 0:
        print("uv not found: installing it with pip (one-time)")
        sh([sys.executable, "-m", "pip", "install", "uv"])
    return [sys.executable, "-m", "uv"]


def _venv_python() -> Path:
    return ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def cmd_setup(_args: argparse.Namespace) -> int:
    """One-command bootstrap on a plain Python 3.11+: uv, locked .venv, Browser library node deps."""
    if not shutil.which("npm"):
        print("Node.js (with npm) is required by the Browser library. Install Node.js 22 LTS from")
        print("https://nodejs.org (or: winget install OpenJS.NodeJS.LTS), open a NEW terminal, re-run setup.")
        return 1
    if rc := sh([*_uv(), "sync", "--locked"]):  # exact versions from uv.lock, same as CI
        return rc
    if rc := sh([str(_venv_python()), "-m", "Browser.entry", "init", "--skip-browsers"]):  # tests drive Edge
        print("Browser library initialisation failed; see the output above.")
        return rc
    activate = r".venv\Scripts\Activate.ps1" if os.name == "nt" else "source .venv/bin/activate"
    print(f"\nDone. Activate the environment before running anything else:\n    {activate}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("test", help="run Robot suites")
    t.add_argument("suite", nargs="?", default="smoke", choices=SUITES)
    t.add_argument("--env", "-e", default=os.environ.get("TEST_ENV", "local"))
    t.add_argument("--parallel", "-p", type=int, default=1, help="pabot processes (default 1 = plain robot)")
    t.add_argument("--include", "-i", action="append", help="extra tag to include (repeatable)")
    t.add_argument("--exclude", "-x", action="append", help="tag to exclude (repeatable)")
    t.add_argument("--headed", action="store_true", help="show the browser")
    t.add_argument("--dryrun", action="store_true")
    t.add_argument("--rerun-failed", action="store_true", help="re-run only failures from the last run")
    t.set_defaults(func=cmd_test)

    t.add_argument("--feature", "-f", action="append", help="only this feature's tests (repeatable)")

    new = sub.add_parser("new", help="scaffold a feature or a UI page suite")
    new_sub = new.add_subparsers(dest="kind", required=True)
    nf = new_sub.add_parser("feature", help="features/<name>/ + tests/<name>/ + regenerated CODEOWNERS/standard suite")
    nf.add_argument("name", help="snake_case feature name, e.g. invoices")
    nf.add_argument("--team", required=True, help="owning team slug, e.g. billing-team (becomes owner-<team> tag)")
    nf.add_argument("--owner", action="append", help="GitHub owner(s) for CODEOWNERS, e.g. @org/billing-team")
    nf.add_argument("--endpoint", action="append", help="'METHOD /path/{id}' (repeatable; at least one GET)")
    nf.add_argument("--depends-on", action="append", help="feature whose public keywords this one uses")
    nf.add_argument("--description", help="one line: what the feature does")
    nu = new_sub.add_parser("ui", help="page object + use case + ui suite in an existing feature")
    nu.add_argument("feature")
    nu.add_argument("name", help="snake_case page name, e.g. invoice_list")
    nu.add_argument("--url", required=True, help="path of the page, e.g. /invoices")
    new.set_defaults(func=cmd_new)

    for name, func, help_ in [
        ("lint", cmd_lint, "all static gates: robocop, ruff, mypy, robotcode, architecture check"),
        ("check", cmd_check, "architecture rules only (fast)"),
        ("generate", cmd_generate, "regenerate CODEOWNERS and the standard API suite from feature manifests"),
        ("format", cmd_format, "auto-fix robot + python formatting"),
        ("utest", cmd_utest, "pytest for the Python keyword library"),
        ("stub", cmd_stub, "run the stub backend in the foreground"),
        ("setup", cmd_setup, "install dependencies + Browser library node deps (uses installed Edge)"),
    ]:
        sub.add_parser(name, help=help_).set_defaults(func=func)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
