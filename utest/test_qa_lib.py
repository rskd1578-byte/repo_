"""Unit tests for the Python keyword library. Fast, no SUT needed; run with `python run.py utest`."""

import re
from pathlib import Path

import pytest
import yaml
from openpyxl import load_workbook

from qa_lib import QaLibrary
from qa_lib.adapters import email as email_adapter
from qa_lib.adapters.messaging import create_source
from qa_lib.keywords.email import EmailKeywords
from qa_lib.keywords.files import FileKeywords
from qa_lib.keywords.inputs import InputFileKeywords
from qa_lib.keywords.testdata import TestDataKeywords

FEATURES = Path(__file__).resolve().parent.parent / "features"
ORDERS_DATA = FEATURES / "orders/data"
IMPORTS_DATA = FEATURES / "imports/data"
XML_TEMPLATE, IMPORT_XSD = "imports/order_import.xml.j2", "imports/order_import.xsd"
VALID_XML = (
    '<OrderReport xmlns="urn:example:orders:report:1"><OrderId>1</OrderId><CustomerId>c</CustomerId>'
    '<Amount currency="EUR">1.00</Amount><Status>CREATED</Status><CreatedAt>2026-01-01T00:00:00+00:00</CreatedAt>'
    "</OrderReport>"
)


def test_library_exposes_keywords_from_all_components():
    names = set(QaLibrary().get_keyword_names())
    assert {"unique_id", "xml_should_be_valid_against_xsd", "wait_for_event"} <= names


def test_unique_ids_do_not_collide():
    kw = TestDataKeywords()
    assert len({kw.unique_id() for _ in range(500)}) == 500


def test_payload_keeps_explicit_empty_customer_id():
    assert TestDataKeywords().build_order_payload(customer_id="")["customerId"] == ""


def test_xsd_validation_reports_errors():
    files = FileKeywords()
    files.xml_should_be_valid_against_xsd(VALID_XML, ORDERS_DATA / "xsd/order_report.xsd")
    with pytest.raises(AssertionError, match="Amount"):
        files.xml_should_be_valid_against_xsd(VALID_XML.replace("1.00", "abc"), ORDERS_DATA / "xsd/order_report.xsd")


def test_xpath_value():
    assert FileKeywords().get_xml_value(VALID_XML, "/r:OrderReport/r:Amount/@currency") == "EUR"


def test_json_schema_lists_violations():
    with pytest.raises(AssertionError, match=r"\$\.amount"):
        FileKeywords().json_should_match_schema(
            {"id": "x", "customerId": "c", "amount": -1, "currency": "EUR", "status": "CREATED", "createdAt": "t"},
            ORDERS_DATA / "schemas/order.schema.json",
        )


def test_unknown_messaging_adapter_is_rejected():
    with pytest.raises(ValueError, match="Unknown messaging adapter"):
        create_source({"adapter": "carrier-pigeon"})


# ---------------------------------------------------------------- input files
@pytest.fixture
def inputs(tmp_path):
    kw = InputFileKeywords(TestDataKeywords(), FileKeywords())
    kw._workdir_override = tmp_path
    return kw


def test_case_gets_unique_reference_and_customers(inputs):
    a = inputs.load_test_case("imports/order_imports", "valid_multi_order")
    b = inputs.load_test_case("imports/order_imports", "valid_multi_order")
    assert a["reference"] != b["reference"]
    customers = [o["customer"] for o in a["orders"] + b["orders"]]
    assert len(set(customers)) == len(customers)


def test_explicit_customer_values_are_kept(inputs):
    assert inputs.load_test_case("imports/order_imports", "missing_customer")["orders"][0]["customer"] == ""


def test_unknown_case_lists_known_cases(inputs):
    with pytest.raises(AssertionError, match="valid_single_order"):
        inputs.load_test_case("imports/order_imports", "nope")


def test_every_catalogue_case_renders_schema_valid_xml(inputs):
    for name in yaml.safe_load((IMPORTS_DATA / "datasets/order_imports.yaml").read_text()):
        path = inputs.create_xml_input_file(
            inputs.load_test_case("imports/order_imports", name), XML_TEMPLATE, IMPORT_XSD
        )
        assert path.read_text().count("<Order>") == len(inputs.load_test_case("imports/order_imports", name)["orders"])


def test_xml_values_are_escaped(inputs):
    case = inputs.load_test_case("imports/order_imports", "valid_single_order")
    case["orders"][0]["customer"] = "A&B <Ltd>"
    path = inputs.create_xml_input_file(case, XML_TEMPLATE, IMPORT_XSD)
    assert FileKeywords().get_xml_value(path.read_bytes(), "//i:CustomerId", {"i": "urn:example:orders:import:1"}) == (
        "A&B <Ltd>"
    )


def test_excel_file_follows_template_layout(inputs):
    case = inputs.load_test_case("imports/order_imports", "valid_multi_order")
    sheet = load_workbook(inputs.create_excel_input_file(case, "imports/order_import.xlsx")).active
    assert sheet["B1"].value == case["reference"]
    assert [c.value for c in sheet[3]][:3] == ["CustomerId", "Amount", "Currency"]
    assert sheet.cell(row=4, column=1).value == case["orders"][0]["customer"]
    assert sheet.cell(row=6, column=2).value == 99.99


def test_sample_placeholders_are_substituted(inputs):
    path = inputs.copy_sample_input("imports/wrong_namespace.xml", reference="imp-123")
    assert "imp-123" in path.read_text()
    assert "${reference}" not in path.read_text()


def test_multipart_guesses_content_type(inputs, tmp_path):
    f = tmp_path / "a.xml"
    f.write_text("<a/>")
    assert inputs.multipart_file(f)["file"][2] in {"application/xml", "text/xml"}


def test_email_is_sent_with_attachment(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setitem(
        email_adapter.SENDERS, "smtp", lambda **_: type("S", (), {"send": lambda self, m: sent.append(m)})()
    )
    f = tmp_path / "imp-1.xml"
    f.write_text("<a/>")
    EmailKeywords().send_email_with_attachment({"from": "a@x", "to": "b@x"}, f, subject="Order import imp-1")
    (attachment,) = list(sent[0].iter_attachments())
    assert attachment.get_filename() == "imp-1.xml"


def test_bad_data_reference_explains_the_format(inputs):
    with pytest.raises(AssertionError, match=re.escape("must be '<feature>/<name>'")):
        inputs.load_test_case("order_imports", "valid_single_order")
    with pytest.raises(AssertionError, match=re.escape("not found: expected features/imports/data/datasets/nope.yaml")):
        inputs.load_test_case("imports/nope", "valid_single_order")


def test_feature_file_resolves_contracts(inputs):
    assert inputs.feature_file("orders", "schemas/order.schema.json").name == "order.schema.json"
