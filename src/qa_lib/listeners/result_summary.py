"""Listener API v3: writes a compact per-test summary JSON next to output.xml.

This is the hook point for observability: push the same data to Slack, Jira/Xray,
a metrics backend, etc. Keep side-effects here, never in keywords or tests.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from robot import result as res
from robot import running
from robot.api.interfaces import ListenerV3
from robot.libraries.BuiltIn import BuiltIn


class ResultSummaryListener(ListenerV3):
    def __init__(self) -> None:
        self.tests: list[dict[str, Any]] = []
        self.output_dir: Path | None = None

    def start_suite(self, data: running.TestSuite, result: res.TestSuite) -> None:
        if self.output_dir is None:
            self.output_dir = Path(BuiltIn().get_variable_value("${OUTPUT DIR}"))

    def end_test(self, data: running.TestCase, result: res.TestCase) -> None:
        self.tests.append(
            {
                "name": result.full_name,
                "status": result.status,
                "elapsed_s": round(result.elapsed_time.total_seconds(), 2),
                "tags": list(result.tags),
                "message": result.message[:500],
            }
        )

    def close(self) -> None:
        if self.output_dir is None:
            return
        # pabot runs one listener per process; give each its own file.
        suffix = os.environ.get("PABOTEXECUTIONPOOLID")
        name = f"summary-{suffix}.json" if suffix is not None else "summary.json"
        counts = {s: sum(t["status"] == s for t in self.tests) for s in ("PASS", "FAIL", "SKIP")}
        (self.output_dir / name).write_text(json.dumps({"counts": counts, "tests": self.tests}, indent=2))
