from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from jsonschema import Draft202012Validator
from lxml import etree
from robot.api import logger
from robot.api.deco import keyword

# Hardened parser: generated files are untrusted input (no entity expansion / XXE, no network).
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


class FileKeywords:
    """Validation of generated artefacts: XML against XSD, JSON against JSON Schema, XPath reads."""

    @keyword
    def xml_should_be_valid_against_xsd(self, xml: str | bytes, xsd_path: str) -> None:
        """Fails listing every schema violation (not just the first)."""
        schema = etree.XMLSchema(etree.parse(str(xsd_path), _PARSER))
        doc = etree.fromstring(xml.encode() if isinstance(xml, str) else xml, _PARSER)
        if not schema.validate(doc):
            errors = "\n".join(f"line {e.line}: {e.message}" for e in cast(Iterable[Any], schema.error_log))
            raise AssertionError(f"XML is not valid against {Path(xsd_path).name}:\n{errors}")
        logger.info(f"XML valid against {Path(xsd_path).name}")

    @keyword
    def get_xml_value(self, xml: str | bytes, xpath: str, namespaces: dict[str, str] | None = None) -> str:
        """Text of the single node matching ``xpath``. Prefix ``r:`` maps to the report namespace by default."""
        ns = namespaces or {"r": "urn:example:orders:report:1"}
        doc = etree.fromstring(xml.encode() if isinstance(xml, str) else xml, _PARSER)
        result = doc.xpath(xpath, namespaces=ns)
        if not isinstance(result, list) or len(result) != 1:
            count = len(result) if isinstance(result, list) else "a non-node result"
            raise AssertionError(f"Expected exactly one match for '{xpath}', got {count}")
        node = result[0]
        if isinstance(node, str):  # attribute or text() result
            return str(node)
        if isinstance(node, etree._Element):
            return node.text or ""
        raise AssertionError(f"'{xpath}' matched an unsupported node type: {type(node).__name__}")

    @keyword
    def json_should_match_schema(self, data: dict[str, Any] | list[Any] | str, schema_path: str) -> None:
        """Fails listing every violation with its JSON path."""
        if isinstance(data, str):
            data = json.loads(data)
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
        errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
        if errors:
            lines = "\n".join(f"$.{'.'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors)
            raise AssertionError(f"JSON does not match {Path(schema_path).name}:\n{lines}")
