"""Regenerates features/imports/data/templates/order_import.xlsx (the Excel upload format).

The committed .xlsx is the source of truth for layout; this script documents how it was made and
recreates it if the format changes. Layout: B1 = import reference, row 3 = headers, rows 4.. = orders.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

OUT = Path(__file__).resolve().parent.parent / "features/imports/data/templates/order_import.xlsx"


def main() -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws["A1"], ws["B1"] = "Import reference", ""
    ws["A1"].font = Font(bold=True)
    headers = ["CustomerId", "Amount", "Currency"]
    for col, name in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col, value=name)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDEBF7")
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 12
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
