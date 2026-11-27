# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading an uploaded file: CSV (UTF-8, with or without a byte-order mark) or Excel (``.xlsx``, first sheet).

The first row holds the column names. Every cell comes back as text (``registry.describe``); fully blank rows are
dropped. Problems raise ``ValidationError`` with a message for staff; nothing from the file goes into it.
"""

import csv
import io
import zipfile
from collections.abc import Iterator
from typing import IO

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from open_ams.imports.registry import describe


def read(file: IO[bytes], filename: str) -> tuple[list[str], list[list[str]]]:
    """The column names and the data rows of ``file``; the format comes from the name's extension."""
    name = filename.lower()
    if name.endswith(".csv") or name.endswith(".txt"):
        rows = _csv_rows(file)
    elif name.endswith(".xlsx"):
        rows = _xlsx_rows(file)
    else:
        raise ValidationError(_("Upload a CSV file (.csv) or an Excel workbook (.xlsx)."))
    try:
        header = next(rows)
    except StopIteration:
        raise ValidationError(_("The file is empty.")) from None
    headers = [h.strip() for h in header]
    while headers and not headers[-1]:
        headers.pop()
    if not headers:
        raise ValidationError(_("The first row must hold the column names."))
    if any(not h for h in headers):
        raise ValidationError(_("Every column needs a name in the first row."))
    if len(set(headers)) != len(headers):
        raise ValidationError(_("Two columns have the same name; give each column its own name."))
    data = []
    for row in rows:
        if any(cell for cell in row):
            if any(cell for cell in row[len(headers) :]):
                raise ValidationError(
                    _("Row %(number)d has more cells than there are column names.") % {"number": len(data) + 1}
                )
            data.append((row + [""] * len(headers))[: len(headers)])
    return headers, data


def _csv_rows(file: IO[bytes]) -> Iterator[list[str]]:
    try:
        text = file.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValidationError(_("The file is not UTF-8 text; save it as CSV UTF-8 and upload it again.")) from None
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), dialect))
    except csv.Error:
        raise ValidationError(_("The CSV file could not be read; check its quotes.")) from None
    for row in rows:
        yield [describe(cell) for cell in row]


def _xlsx_rows(file: IO[bytes]) -> Iterator[list[str]]:
    # openpyxl parses the XML with defusedxml when it is installed (it is a dependency): no entity expansion attacks.
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(file, read_only=True, data_only=True)
    except zipfile.BadZipFile, KeyError, OSError, ValueError:
        raise ValidationError(_("The Excel file could not be read; save it as .xlsx and upload it again.")) from None
    try:
        sheet = workbook.worksheets[0]
        for row in sheet.iter_rows(values_only=True):
            yield [_cell(cell) for cell in row]
    finally:
        workbook.close()


def _cell(value: object) -> str:
    import datetime

    if isinstance(value, datetime.datetime):
        # Excel has no separate date type: a date is a datetime at midnight.
        return value.date().isoformat() if value.time() == datetime.time() else value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    return describe(value)
