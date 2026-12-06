"""Input files for the system under test: XML and Excel generated from catalogue cases, plus static samples.

All test data belongs to a feature and is addressed as ``<feature>/<name>``:

    features/<feature>/data/datasets/<name>.yaml     scenario catalogues
    features/<feature>/data/templates/<name>         XML (Jinja2) and Excel templates
    features/<feature>/data/samples/<name>           static files a generator must not produce
    features/<feature>/data/xsd|schemas/<name>       contracts

Design rules (see docs/ARCHITECTURE.md, "Test data and input files"):
* Scenarios live in catalogues, not in .robot files and not as hand-made files.
* Every generated file gets a unique import reference and unique customers -> parallel-safe.
* Files are written to a per-test folder under the run's output dir -> no collisions between
  pabot processes, and every input that was sent is kept next to the report for debugging.
* Static samples are copied, never modified in place.
"""

from __future__ import annotations

import copy
import mimetypes
import os
import re
import shutil
import tempfile
from pathlib import Path
from string import Template
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from openpyxl import load_workbook
from robot.api import logger
from robot.api.deco import keyword
from robot.libraries.BuiltIn import BuiltIn, RobotNotRunningError

from qa_lib.keywords.files import FileKeywords
from qa_lib.keywords.testdata import TestDataKeywords

REPO_FEATURES_DIR = Path(__file__).resolve().parents[3] / "features"
EXCEL_REFERENCE_CELL = "B1"
EXCEL_FIRST_DATA_ROW = 4
EXCEL_COLUMNS = ("customer", "amount", "currency")  # order of columns A, B, C


def _robot_var(name: str) -> Any:
    try:
        return BuiltIn().get_variable_value(name)
    except RobotNotRunningError:  # called from pytest
        return None


class InputFileKeywords:
    """Builds the files we feed into the system: XML uploads, Excel uploads, email attachments."""

    def __init__(self, testdata: TestDataKeywords, files: FileKeywords) -> None:
        self._testdata = testdata
        self._files = files
        self._workdir_override: Path | None = None  # used by unit tests

    # ------------------------------------------------------------------ paths
    @property
    def features_dir(self) -> Path:
        return Path(_robot_var("${FEATURES_DIR}") or REPO_FEATURES_DIR)

    def _data(self, ref: str, kind: str) -> Path:
        """``<feature>/<name>`` -> features/<feature>/data/<kind>/<name>, with a helpful error."""
        feature, sep, name = ref.partition("/")
        if not sep or not name:
            raise AssertionError(f"Data reference '{ref}' must be '<feature>/<name>', e.g. 'imports/order_imports'")
        path = self.features_dir / feature / "data" / kind / name
        if not path.exists():
            raise AssertionError(f"'{ref}' not found: expected {path.relative_to(self.features_dir.parent)}")
        return path

    @keyword
    def feature_file(self, feature: str, relative: str) -> Path:
        """Path of a file in a feature's data folder, e.g. ``Feature File  orders  schemas/order.schema.json``."""
        kind, _, name = relative.partition("/")
        return self._data(f"{feature}/{name}", kind)

    @keyword
    def test_workdir(self) -> Path:
        """Per-test folder for generated inputs: ``<run outdir>/inputs/<suite>/<test>``.

        Suite + test name is unique within a run, so pabot processes never share a folder, and all
        inputs sit in one tree next to the merged report (pabot's per-process dirs are skipped).
        """
        base = self._workdir_override or _run_output_dir() / "inputs"
        suite = _robot_var("${SUITE NAME}") or "suite"
        test = _robot_var("${TEST NAME}") or "setup"
        path = base / _slug(suite) / _slug(test)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @keyword
    def write_test_file(self, filename: str, content: str = "") -> Path:
        """Writes an ad-hoc file (e.g. a wrong file type for a negative test) into the test folder."""
        path = self.test_workdir() / filename
        path.write_text(content, encoding="utf-8")
        _log_file(path)
        return path

    # ------------------------------------------------------------------ catalogue
    @keyword
    def load_test_case(self, dataset: str, name: str) -> dict[str, Any]:
        """Loads case ``name`` from catalogue ``<feature>/<dataset>`` and makes it unique for this test.

        Adds ``name`` and a unique ``reference``; replaces ``customer: auto`` with unique ids.
        Example: ``Load Test Case    imports/order_imports    valid_single_order``
        """
        path = self._data(f"{dataset}.yaml", "datasets")
        catalogue = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if name not in catalogue:
            raise AssertionError(f"No case '{name}' in {path.name}. Known: {', '.join(sorted(catalogue))}")
        case: dict[str, Any] = copy.deepcopy(catalogue[name])
        case["name"] = name
        case["reference"] = self._testdata.unique_id("imp")
        for order in case.get("orders", []):
            if order.get("customer") == "auto":
                order["customer"] = self._testdata.unique_id("cust")
        logger.info(f"Test case '{name}' (reference {case['reference']}): {case.get('description', '')}")
        return case

    # ------------------------------------------------------------------ generators
    @keyword
    def create_xml_input_file(self, case: dict[str, Any], template: str, xsd: str | None = None) -> Path:
        """Renders the case with ``<feature>/<template>`` into an XML file and returns its path.

        With ``xsd`` (``<feature>/<file>``) the file is validated before it is used, so a broken
        template or case fails here as a TEST DATA error, never as a misleading system error.
        """
        template_path = self._data(template, "templates")
        env = Environment(
            loader=FileSystemLoader(template_path.parent),
            autoescape=select_autoescape(["xml", "j2"]),
            undefined=StrictUndefined,
            keep_trailing_newline=True,
        )
        content = env.get_template(template_path.name).render(**case)
        path = self.test_workdir() / f"{case['reference']}.xml"
        path.write_text(content, encoding="utf-8")
        if xsd:
            self._files.xml_should_be_valid_against_xsd(content, str(self._data(xsd, "xsd")))
        _log_file(path)
        return path

    @keyword
    def create_excel_input_file(self, case: dict[str, Any], template: str) -> Path:
        """Fills the ``<feature>/<template>`` workbook (reference in B1, orders from row 4); returns the new file."""
        workbook = load_workbook(self._data(template, "templates"))
        sheet = workbook.active
        if sheet is None:
            raise AssertionError(f"Template {template} has no active sheet")
        sheet[EXCEL_REFERENCE_CELL] = case["reference"]
        for offset, order in enumerate(case.get("orders", [])):
            for col, key in enumerate(EXCEL_COLUMNS, start=1):
                value = order.get(key)
                sheet.cell(
                    row=EXCEL_FIRST_DATA_ROW + offset, column=col, value=float(value) if key == "amount" else value
                )
        path = self.test_workdir() / f"{case['reference']}.xlsx"
        workbook.save(path)
        _log_file(path)
        return path

    @keyword
    def copy_sample_input(self, sample: str, **substitutions: str) -> Path:
        """Copies sample ``<feature>/<file>`` into the test folder, replacing ``${name}`` placeholders.

        Binary samples are copied byte for byte. Placeholders keep static files parallel-safe too.
        """
        source = self._data(sample, "samples")
        target = self.test_workdir() / source.name
        if substitutions:
            text = Template(source.read_text(encoding="utf-8")).safe_substitute(substitutions)
            target.write_text(text, encoding="utf-8")
        else:
            shutil.copyfile(source, target)
        _log_file(target)
        return target

    @keyword
    def multipart_file(
        self, path: str | Path, content_type: str | None = None, field: str = "file"
    ) -> dict[str, tuple[str, bytes, str]]:
        """``files=`` argument for RequestsLibrary uploads. Content type is guessed unless given."""
        file_path = Path(path)
        ctype = content_type or mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        return {field: (file_path.name, file_path.read_bytes(), ctype)}


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("_")[:80] or "x"


def _run_output_dir() -> Path:
    """The run's top-level output dir, also when called inside a pabot worker (<outdir>/pabot_results/<n>)."""
    outdir = _robot_var("${OUTPUT DIR}")
    if not outdir:
        return Path(tempfile.gettempdir()) / "qa-inputs"
    path = Path(outdir)
    return path.parent.parent if path.parent.name == "pabot_results" else path


def _log_file(path: Path) -> None:
    # Relative to the run root, where the merged log.html lives (works for plain robot and pabot).
    href = os.path.relpath(path, _run_output_dir())
    logger.info(f'Input file: <a href="{href}">{path.name}</a>', html=True)
