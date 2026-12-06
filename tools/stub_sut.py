"""Tiny stand-in for the real backend so the suites run on a fresh clone with no deployment.

It mimics the shape of a Spring Boot service:
  * /actuator/health, a REST resource with problem+json errors, an XML report export
  * file imports (XML / Excel upload, async processing, status resource, duplicate detection)
  * an SMTP inbox that imports XML/Excel attachments (what the real mailbox poller will do)
  * a SQLite table, a server-rendered UI page and an event feed (Kafka in a real environment)

    python tools/stub_sut.py --port 8765 --smtp-port 8025 --db results/stub.db

Uses the project's own dependencies only (lxml, openpyxl). Not a test target; keep it dumb.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import socketserver
import sqlite3
import threading
import time
import uuid
from datetime import UTC, datetime
from email import message_from_bytes
from email.message import Message
from email.parser import BytesParser
from email.policy import default as email_policy
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from lxml import etree
from openpyxl import load_workbook

USER, PASSWORD = "qa-user", "qa-password"
SESSION_COOKIE = "STUBSESSION"
CURRENCIES = ("EUR", "USD", "INR")
MAX_UPLOAD_BYTES = 1_000_000
PROCESSING_DELAY_S = 0.3  # imports are asynchronous, like the real service
IMPORT_NS = "urn:example:orders:import:1"
XSD_PATH = Path(__file__).resolve().parent.parent / "features/imports/data/xsd/order_import.xsd"
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True)

_lock = threading.Lock()
_events: list[dict] = []
_imports: dict[str, dict[str, Any]] = {}
DB_PATH = "results/stub.db"


# ====================================================================== domain
def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with _db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS orders (
                   id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, amount REAL NOT NULL,
                   currency TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)"""
        )


def validate_order(order: dict[str, Any]) -> list[str]:
    errors = []
    if not order.get("customerId"):
        errors.append("customerId is required")
    if not isinstance(order.get("amount"), (int, float)) or order["amount"] <= 0:
        errors.append("amount must be > 0")
    if order.get("currency") not in CURRENCIES:
        errors.append(f"currency must be one of {', '.join(CURRENCIES)}")
    return errors


def create_order(order: dict[str, Any]) -> dict[str, Any]:
    row = {
        "id": str(uuid.uuid4()),
        "customer_id": order["customerId"],
        "amount": float(order["amount"]),
        "currency": order["currency"],
        "status": "CREATED",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    with _db() as conn:
        conn.execute("INSERT INTO orders VALUES (:id, :customer_id, :amount, :currency, :status, :created_at)", row)
    with _lock:
        _events.append({"type": "OrderCreated", "orderId": row["id"], "customerId": row["customer_id"]})
    return row


def order_json(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "amount": row["amount"],
        "currency": row["currency"],
        "status": row["status"],
        "createdAt": row["created_at"],
    }


# ====================================================================== imports
class ImportRejectedError(Exception):
    pass


def parse_xml_import(content: bytes) -> tuple[str, list[dict[str, Any]]]:
    try:
        doc = etree.fromstring(content, _PARSER)
    except etree.XMLSyntaxError as exc:
        raise ImportRejectedError(f"malformed XML: {exc}") from exc
    schema = etree.XMLSchema(etree.parse(str(XSD_PATH), _PARSER))
    if not schema.validate(doc):
        raise ImportRejectedError("schema violation: " + "; ".join(e.message for e in schema.error_log))
    ns = {"i": IMPORT_NS}
    reference = doc.findtext("i:ImportReference", namespaces=ns) or ""
    orders = []
    for node in doc.iterfind("i:Orders/i:Order", namespaces=ns):
        amount = node.find("i:Amount", namespaces=ns)
        orders.append(
            {
                "customerId": node.findtext("i:CustomerId", default="", namespaces=ns),
                "amount": float(amount.text) if amount is not None and amount.text else None,
                "currency": amount.get("currency") if amount is not None else None,
            }
        )
    return reference, orders


def parse_excel_import(content: bytes) -> tuple[str, list[dict[str, Any]]]:
    try:
        sheet = load_workbook(io.BytesIO(content), read_only=True).active
    except Exception as exc:
        raise ImportRejectedError(f"unreadable Excel file: {exc}") from exc
    rows = list(sheet.iter_rows(values_only=True))
    reference = str(rows[0][1] or "") if rows else ""
    if len(rows) < 3 or tuple(rows[2][:3]) != ("CustomerId", "Amount", "Currency"):
        raise ImportRejectedError("Excel layout: expected headers CustomerId, Amount, Currency in row 3")
    orders = [
        {"customerId": r[0] or "", "amount": r[1], "currency": r[2]}
        for r in rows[3:]
        if any(v not in (None, "") for v in r[:3])
    ]
    return reference, orders


def peek_reference(filename: str, content: bytes) -> str | None:
    try:
        return (parse_xml_import if filename.endswith(".xml") else parse_excel_import)(content)[0] or None
    except ImportRejectedError:
        return None


def submit_import(filename: str, content: bytes, source: str) -> dict[str, Any]:
    record = {
        "id": str(uuid.uuid4()),
        "reference": peek_reference(filename, content),
        "source": source,
        "filename": filename,
        "status": "PROCESSING",
        "createdOrderIds": [],
        "errors": [],
        "receivedAt": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    with _lock:
        _imports[record["id"]] = record
    threading.Thread(target=_process, args=(record, filename, content), daemon=True).start()
    return record


def _validated_orders(filename: str, content: bytes) -> list[dict[str, Any]]:
    parse = parse_xml_import if filename.endswith(".xml") else parse_excel_import
    _reference, orders = parse(content)
    if not orders:
        raise ImportRejectedError("file contains no orders")
    errors = [f"order {i}: {e}" for i, o in enumerate(orders, start=1) for e in validate_order(o)]
    if errors:  # all-or-nothing: one bad order rejects the file
        raise ImportRejectedError("; ".join(errors))
    return orders


def _process(record: dict[str, Any], filename: str, content: bytes) -> None:
    time.sleep(PROCESSING_DELAY_S)
    try:
        orders = _validated_orders(filename, content)
    except ImportRejectedError as exc:
        update: dict[str, Any] = {"status": "REJECTED", "errors": [str(exc)]}
    else:
        update = {"status": "COMPLETED", "createdOrderIds": [create_order(o)["id"] for o in orders]}
    with _lock:
        record.update(update)


def reference_taken(reference: str | None) -> bool:
    with _lock:
        return bool(reference) and any(r["reference"] == reference for r in _imports.values())


def _multipart_file(content_type: str, body: bytes) -> tuple[str, bytes, str] | None:
    message = BytesParser(policy=email_policy).parsebytes(
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode() + body
    )
    for part in message.iter_parts() if message.is_multipart() else []:
        if part.get_param("name", header="content-disposition") == "file":
            return part.get_filename() or "", part.get_payload(decode=True) or b"", part.get_content_type()
    return None


# ====================================================================== HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "StubSUT/1.0"

    def log_message(self, fmt, *args):  # keep test output quiet
        pass

    def _send(self, status, body=b"", ctype="application/json", headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _problem(self, status, detail):
        problem = {"type": "about:blank", "title": status.phrase, "status": status.value, "detail": detail}
        self._send(status, problem, "application/problem+json")

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _basic_auth_ok(self):
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        return base64.b64decode(header[6:]).decode() == f"{USER}:{PASSWORD}"

    def _logged_in(self):
        return f"{SESSION_COOKIE}=ok" in (self.headers.get("Cookie") or "")

    def _order(self, order_id):
        with _db() as conn:
            return conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()

    # ------------------------------------------------------------------ GET
    def do_GET(self):
        url = urlsplit(self.path)
        path, query = url.path, parse_qs(url.query)
        if path == "/actuator/health":
            return self._send(HTTPStatus.OK, {"status": "UP"})
        if path == "/_stub/events":
            with _lock:
                return self._send(HTTPStatus.OK, list(_events))
        if path == "/login":
            return self._send(HTTPStatus.OK, LOGIN_HTML, "text/html")
        if path == "/orders":
            if not self._logged_in():
                return self._send(HTTPStatus.FOUND, headers={"Location": "/login"})
            return self._send(HTTPStatus.OK, self._orders_page(), "text/html")
        if not path.startswith("/api/"):
            return self._problem(HTTPStatus.NOT_FOUND, "No such route")
        if not self._basic_auth_ok():
            return self._problem(HTTPStatus.UNAUTHORIZED, "Missing or invalid credentials")
        parts = path.strip("/").split("/")
        if parts[1:] == ["imports"]:
            reference = (query.get("reference") or [""])[0]
            with _lock:
                found = [dict(r) for r in _imports.values() if r["reference"] == reference]
            return self._send(HTTPStatus.OK, found)
        if len(parts) == 3 and parts[1] == "imports":
            with _lock:
                record = _imports.get(parts[2])
                record = dict(record) if record else None
            if record is None:
                return self._problem(HTTPStatus.NOT_FOUND, f"Import {parts[2]} not found")
            return self._send(HTTPStatus.OK, record)
        if len(parts) >= 3 and parts[1] == "orders":
            order = self._order(parts[2])
            if order is None:
                return self._problem(HTTPStatus.NOT_FOUND, f"Order {parts[2]} not found")
            if len(parts) == 4 and parts[3] == "report.xml":
                return self._send(HTTPStatus.OK, self._report_xml(order), "application/xml")
            if len(parts) == 3:
                return self._send(HTTPStatus.OK, order_json(order))
        return self._problem(HTTPStatus.NOT_FOUND, "No such route")

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/login":
            form = parse_qs(self._body().decode())
            if form.get("username") == [USER] and form.get("password") == [PASSWORD]:
                headers = {"Location": "/orders", "Set-Cookie": f"{SESSION_COOKIE}=ok; Path=/; HttpOnly"}
                return self._send(HTTPStatus.FOUND, headers=headers)
            error = '<p id="login-error" role="alert">Invalid username or password</p>'
            return self._send(HTTPStatus.UNAUTHORIZED, LOGIN_HTML.replace("<!--error-->", error), "text/html")
        if not path.startswith("/api/"):
            return self._problem(HTTPStatus.NOT_FOUND, "No such route")
        if not self._basic_auth_ok():
            return self._problem(HTTPStatus.UNAUTHORIZED, "Missing or invalid credentials")
        if path == "/api/orders":
            return self._post_order()
        if path == "/api/imports":
            return self._post_import()
        return self._problem(HTTPStatus.NOT_FOUND, "No such route")

    def _post_order(self):
        try:
            payload = json.loads(self._body() or b"{}")
        except json.JSONDecodeError:
            return self._problem(HTTPStatus.BAD_REQUEST, "Malformed JSON")
        errors = validate_order(payload)
        if errors:
            return self._problem(HTTPStatus.BAD_REQUEST, "; ".join(errors))
        row = create_order(payload)
        return self._send(HTTPStatus.CREATED, order_json(row), headers={"Location": f"/api/orders/{row['id']}"})

    def _post_import(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_UPLOAD_BYTES:
            return self._problem(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"Upload limit is {MAX_UPLOAD_BYTES} bytes")
        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data"):
            return self._problem(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Use multipart/form-data with a 'file' part")
        upload = _multipart_file(content_type, self._body())
        if upload is None:
            return self._problem(HTTPStatus.BAD_REQUEST, "Missing 'file' part")
        filename, content, _ctype = upload
        if not filename.lower().endswith((".xml", ".xlsx")):
            return self._problem(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Only .xml and .xlsx files are accepted")
        if not content:
            return self._problem(HTTPStatus.BAD_REQUEST, "File is empty")
        reference = peek_reference(filename.lower(), content)
        if reference_taken(reference):
            return self._problem(HTTPStatus.CONFLICT, f"Import reference {reference} was already submitted")
        record = submit_import(filename.lower(), content, source="upload")
        return self._send(HTTPStatus.ACCEPTED, record, headers={"Location": f"/api/imports/{record['id']}"})

    # ------------------------------------------------------------------ views
    def _orders_page(self):
        with _db() as conn:
            rows = conn.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
        trs = "".join(
            f'<tr data-order-id="{escape(r["id"])}"><td>{escape(r["id"])}</td><td>{escape(r["customer_id"])}</td>'
            f'<td>{r["amount"]:.2f} {escape(r["currency"])}</td><td class="status">{escape(r["status"])}</td></tr>'
            for r in rows
        )
        return (
            "<!doctype html><html><head><title>Orders</title></head><body>"
            '<h1 data-testid="page-title">Orders</h1><table id="orders"><thead><tr><th>ID</th><th>Customer</th>'
            f"<th>Amount</th><th>Status</th></tr></thead><tbody>{trs}</tbody></table></body></html>"
        )

    @staticmethod
    def _report_xml(o):
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n<OrderReport xmlns="urn:example:orders:report:1">'
            f"<OrderId>{escape(o['id'])}</OrderId><CustomerId>{escape(o['customer_id'])}</CustomerId>"
            f'<Amount currency="{o["currency"]}">{o["amount"]:.2f}</Amount><Status>{o["status"]}</Status>'
            f"<CreatedAt>{o['created_at']}</CreatedAt></OrderReport>"
        )


LOGIN_HTML = """<!doctype html><html><head><title>Sign in</title></head><body>
<h1 data-testid="page-title">Sign in</h1><!--error-->
<form method="post" action="/login">
  <label>Username <input id="username" name="username" autocomplete="username"></label>
  <label>Password <input id="password" name="password" type="password"></label>
  <button id="sign-in" type="submit">Sign in</button>
</form></body></html>"""


# ====================================================================== SMTP inbox
class SmtpHandler(socketserver.StreamRequestHandler):
    """Just enough SMTP for smtplib: every .xml/.xlsx attachment becomes an import (source=email)."""

    def _reply(self, line: str) -> None:
        self.wfile.write(f"{line}\r\n".encode())

    def handle(self) -> None:
        self._reply("220 stub-sut ESMTP")
        while line := self.rfile.readline():
            command = line.decode(errors="replace").strip().upper()
            if command.startswith(("EHLO", "HELO")):
                self._reply("250 stub-sut")
            elif command.startswith(("MAIL FROM", "RCPT TO", "RSET", "NOOP")):
                self._reply("250 OK")
            elif command == "DATA":
                self._reply("354 End data with <CR><LF>.<CR><LF>")
                self._ingest(self._read_data())
                self._reply("250 Queued")
            elif command == "QUIT":
                self._reply("221 Bye")
                return
            else:
                self._reply("502 Command not implemented")

    def _read_data(self) -> bytes:
        lines = []
        while (line := self.rfile.readline()) not in (b".\r\n", b".\n", b""):
            lines.append(line[1:] if line.startswith(b"..") else line)
        return b"".join(lines)

    @staticmethod
    def _ingest(raw: bytes) -> None:
        message: Message = message_from_bytes(raw, policy=email_policy)
        for part in message.walk():
            filename = (part.get_filename() or "").lower()
            if filename.endswith((".xml", ".xlsx")):
                content = part.get_payload(decode=True) or b""
                if not reference_taken(peek_reference(filename, content)):  # duplicates are ignored, like the poller
                    submit_import(filename, content, source="email")


# ====================================================================== main
def main():
    global DB_PATH
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--smtp-port", type=int, default=8025)
    parser.add_argument("--db", default="results/stub.db")
    args = parser.parse_args()
    DB_PATH = args.db
    init_db()
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    smtp = socketserver.ThreadingTCPServer(("127.0.0.1", args.smtp_port), SmtpHandler)
    threading.Thread(target=smtp.serve_forever, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"stub SUT: http://127.0.0.1:{args.port}  smtp://127.0.0.1:{args.smtp_port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
