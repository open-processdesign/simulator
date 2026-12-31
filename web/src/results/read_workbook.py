"""Independent OOXML reader for workbook and browser release tests (JSON on stdin)."""

import base64
import csv
import io
import json
import sys
from decimal import Decimal
from pathlib import Path

try:
    from openpyxl import load_workbook
    from openpyxl.chart import ScatterChart
except ModuleNotFoundError as error:
    if error.name != "openpyxl":
        raise
    sys.exit(77)


def check_case(case):
    book = load_workbook(io.BytesIO(base64.b64decode(case["xlsx"])))
    assert book.sheetnames == list(case["sheets"]), book.sheetnames
    for sheet in book:
        assert sheet.freeze_panes == "A2"
        assert sheet.auto_filter.ref == sheet.calculate_dimension()
        assert sheet.column_dimensions["A"].width >= 12
        for address, expected in case["sheets"][sheet.title].items():
            cell = sheet[address]
            assert cell.value == expected, (
                case["name"], sheet.title, address, cell.value, expected
            )
            if isinstance(expected, (float, int)):
                assert cell.data_type == "n" and cell.number_format != "General"
            elif isinstance(expected, str):
                assert cell.data_type == "s"
        assert all(cell.data_type != "f" for row in sheet for cell in row)
        if "matrices" in case:
            expected = case["matrices"][sheet.title]
            actual = list(sheet.iter_rows(values_only=True))
            assert [list(row) for row in actual] == expected, (case["name"], sheet.title)

    if "chart" in case:
        chart, = book["Chart"]._charts
        assert isinstance(chart, ScatterChart) and chart.display_blanks == "gap"
        actual = [(series.xVal.numRef.f, series.yVal.numRef.f, series.tx.strRef.f)
                  for group in chart._charts for series in group.series]
        assert actual == [tuple(references) for references in case["chart"]]
        assert len(chart._charts) == 2 and chart._charts[1].y_axis.axId == 40
        assert chart.x_axis.scaling.logBase == 10
        assert chart.x_axis.scaling.min == 1
        assert chart.x_axis.scaling.max == 1300

    if "csv" in case:
        separator = ";" if case["lang"] == "tr" else ","
        sheet = book[case["table"]]
        rows = list(csv.reader(io.StringIO(case["csv"].lstrip("\ufeff")), delimiter=separator))
        assert len(rows) == sheet.max_row
        for row, excel in zip(rows, sheet.iter_rows(values_only=True), strict=True):
            assert len(row) == len(excel)
            for text, value in zip(row, excel, strict=True):
                if isinstance(value, (int, float)):
                    assert float(text.replace(",", ".")) == value
                elif value is None:
                    assert text == ""
                elif value.startswith(("=", "+", "-", "@", "\t", "\n", "\r")):
                    assert text == "'" + value
                else:
                    assert text == value


def check_stream_page(path, page):
    """Compare the full results workbook with the rendered English stream table."""
    book = load_workbook(io.BytesIO(Path(path).read_bytes()), read_only=True, data_only=False)
    header, *rows = book["Stream Matrix"].values
    assert list(header[2:]) == page["streams"], header
    assert page["rows"] and page["streams"]
    checked = 0
    for label, unit, *shown in page["rows"]:
        matching = [values for name, basis, *values in rows if (name, basis) == (label, unit)]
        assert len(matching) == 1, (label, unit)
        for stream, actual, display in zip(page["streams"], matching[0], shown, strict=True):
            if display in ("–", "-"):
                assert actual is None, (stream, label, actual)
                continue
            assert type(actual) in (float, int), (stream, label, actual)
            value = Decimal(display.replace(",", ""))
            tolerance = Decimal(1).scaleb(value.as_tuple().exponent) / 2
            assert abs(Decimal(str(actual)) - value) <= tolerance, (stream, label, actual, display)
            checked += 1
    assert checked
    print(f"openpyxl checked {checked} displayed stream values")


if __name__ == "__main__":
    payload = json.load(sys.stdin.buffer)
    if len(sys.argv) == 2:
        check_stream_page(sys.argv[1], payload)
    else:
        for case in payload:
            check_case(case)
        print(f"openpyxl checked {len(payload)} workbooks")
