"""Ways out of a « Heures par projet » report: tables, clipboard text, CSV, Excel, HTML.

Everything is built from two neutral tables, so that a new way out only has to read
them: ``summary_table`` (people against numbers) and ``records`` (one row per timesheet
line: who, when, which project, what, how many hours). ``records`` is the shape a later
automatic transfer needs (a timesheet line in Odoo takes exactly these five values);
nothing is sent anywhere today.
"""

from __future__ import annotations

import csv
import html
import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Final

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from projectflow.core.heures.models import format_hours
from projectflow.core.heures.project_report import (
    OverviewFilter,
    ProjectOverview,
    ProjectReport,
    ReportLine,
)

WEEKDAYS: Final = ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")
RECORD_HEADERS: Final = ("Personne", "Date", "N° projet", "Désignation", "Heures")
NIGHT_MARK: Final = "nuit"
TOTAL: Final = "Total"
HOURS_FORMAT: Final = "0.00"
DATE_FORMAT: Final = "DD.MM.YYYY"
MAX_COLUMN_WIDTH: Final = 60

Cell = str | float | date
Table = list[list[Cell]]


def day_text(day: date) -> str:
    """``12.01.2026``."""
    return f"{day:%d.%m.%Y}"


def weekday_text(day: date) -> str:
    """``lun. 12.01.2026``."""
    return f"{WEEKDAYS[day.weekday()]} {day_text(day)}"


def line_designation(line: ReportLine) -> str:
    """Designation of a line, a night told apart: ``Pose garde-corps (nuit)``."""
    if not line.night:
        return line.designation
    return f"{line.designation} ({NIGHT_MARK})" if line.designation else f"({NIGHT_MARK})"


@dataclass(frozen=True, slots=True)
class TimesheetRecord:
    """One timesheet line, free of any layout: what an export or a transfer reads."""

    employee: str
    day: date
    project: str
    description: str
    hours: float


def records(report: ProjectReport) -> tuple[TimesheetRecord, ...]:
    return tuple(
        TimesheetRecord(line.person, line.day, line.number, line_designation(line), line.hours)
        for line in report.lines
    )


def selection_text(report: ProjectReport) -> str:
    """``5293 + 5301, avec les sous-projets``."""
    numbers = " + ".join(report.selection.numbers)
    return f"{numbers}, avec les sous-projets" if report.selection.with_subprojects else numbers


def period_text(report: ProjectReport) -> str:
    """Period asked for, else the one the lines cover; empty with no line."""
    start = report.selection.start or report.first_day
    end = report.selection.end or report.last_day
    if start is None or end is None:
        return ""
    return f"du {day_text(start)} au {day_text(end)}"


def summary_table(report: ProjectReport) -> Table:
    """People against numbers, a total on each side; the header row comes first."""
    numbers = report.numbers
    table: Table = [["Personne", *numbers, TOTAL]]
    table.extend(
        [person.person, *(person.hours_on(number) for number in numbers), person.hours]
        for person in report.people
    )
    table.append([TOTAL, *(report.hours_on(number) for number in numbers), report.total])
    return table


def detail_table(report: ProjectReport) -> Table:
    table: Table = [list(RECORD_HEADERS)]
    table.extend(
        [record.employee, record.day, record.project, record.description, record.hours]
        for record in records(report)
    )
    return table


def _text(cell: Cell, decimal: str, *, blank_zero: bool = False) -> str:
    if isinstance(cell, date):
        return day_text(cell)
    if isinstance(cell, float | int):
        if blank_zero and not cell:
            return ""
        return format_hours(cell).replace(".", decimal)
    return cell


def table_tsv(table: Table, decimal: str = ".") -> str:
    """One table, tab separated: pastes into Excel or a mail."""
    return "\n".join(
        "\t".join(_text(cell, decimal).replace("\t", " ") for cell in row) for row in table
    )


def to_tsv(report: ProjectReport, decimal: str = ".") -> str:
    """Summary then detail, tab separated: pastes into Excel or a mail as two tables."""
    return "\n\n".join(
        table_tsv(table, decimal) for table in (summary_table(report), detail_table(report))
    )


def to_csv(report: ProjectReport, decimal: str = ".", delimiter: str = ";") -> str:
    """Return the detail, one row per timesheet line, as Excel opens a CSV in French."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    for row in detail_table(report):
        writer.writerow([_text(cell, decimal) for cell in row])
    return buffer.getvalue()


def write_csv(report: ProjectReport, path: Path, decimal: str = ".") -> None:
    # The byte order mark makes Excel read the accents of a double-clicked CSV.
    path.write_text(to_csv(report, decimal), encoding="utf-8-sig", newline="")


def _fill_sheet(sheet: Worksheet, table: Table, *, first_row: int, hours_from: int) -> None:
    """Write ``table`` from ``first_row``; columns from ``hours_from`` hold hours."""
    bold = Font(bold=True)
    for offset, row in enumerate(table):
        for column, cell in enumerate(row, start=1):
            target = sheet.cell(row=first_row + offset, column=column, value=cell)
            if isinstance(cell, datetime | date):
                target.number_format = DATE_FORMAT
            elif isinstance(cell, float | int):
                target.number_format = HOURS_FORMAT
            if offset == 0:
                target.font = bold
                if column >= hours_from:
                    target.alignment = Alignment(horizontal="right")


def _fit_columns(sheet: Worksheet, tables: Sequence[Table]) -> None:
    widths: dict[int, int] = {}
    for table in tables:
        for row in table:
            for column, cell in enumerate(row, start=1):
                widths[column] = max(widths.get(column, 0), len(_text(cell, ".")))
    for column, width in widths.items():
        letter = get_column_letter(column)
        sheet.column_dimensions[letter].width = min(width + 3, MAX_COLUMN_WIDTH)


def write_xlsx(report: ProjectReport, path: Path, *, printed: str = "") -> None:
    """Write a new workbook: « Résumé » (people against numbers) and « Détail » (lines).

    Hours are numbers and days are dates there, ready for a sum or a pivot table.
    """
    workbook = Workbook()
    default = workbook.active
    summary = workbook.create_sheet("Résumé")
    if default is not None:
        workbook.remove(default)
    heading = [
        ["Heures par projet"],
        [f"N° : {selection_text(report)}"],
        [f"Période : {period_text(report) or 'toute la fiche'}"],
    ]
    if printed:
        heading.append([printed])
    for index, row in enumerate(heading, start=1):
        cell = summary.cell(row=index, column=1, value=row[0])
        if index == 1:
            cell.font = Font(bold=True, size=14)
    table = summary_table(report)
    first_row = len(heading) + 2
    _fill_sheet(summary, table, first_row=first_row, hours_from=2)
    for cell in summary[first_row + len(table) - 1]:
        cell.font = Font(bold=True)
    _fit_columns(summary, [table])

    detail = workbook.create_sheet("Détail")
    lines = detail_table(report)
    _fill_sheet(detail, lines, first_row=1, hours_from=len(RECORD_HEADERS))
    _fit_columns(detail, [lines])
    detail.freeze_panes = "A2"
    if report.unsplit:
        apart = workbook.create_sheet("À répartir")
        rows: Table = [list(RECORD_HEADERS)]
        rows.extend(
            [line.person, line.day, line.number, line_designation(line), line.hours]
            for line in report.unsplit
        )
        _fill_sheet(apart, rows, first_row=1, hours_from=len(RECORD_HEADERS))
        _fit_columns(apart, [rows])
    workbook.save(path)


# Qt's rich text reads a small part of CSS: sizes and paddings that it ignores are given
# as HTML attributes (``width``, ``cellpadding``), and the headings keep their own sizes.
_STYLE: Final = (
    "h2{margin-top:0;margin-bottom:4px}"
    "h3{margin-top:16px;margin-bottom:4px}"
    "p{margin-top:0;margin-bottom:2px;color:#444444}"
    "th{border-bottom:1px solid #111111;text-align:left}"
    "td{border-bottom:1px solid #cccccc}"
    ".n{text-align:right}"
    ".t{font-weight:bold}"
)
_TABLE: Final = "<table width='100%' cellspacing='0' cellpadding='4'>"


def _html_table(table: Table, *, numeric_from: int, total_row: bool, decimal: str) -> str:
    out = [_TABLE, "<tr>"]
    for column, cell in enumerate(table[0]):
        css = " class='n'" if column >= numeric_from else ""
        out.append(f"<th{css}>{html.escape(_text(cell, decimal))}</th>")
    out.append("</tr>")
    for index, row in enumerate(table[1:], start=1):
        last = total_row and index == len(table) - 1
        out.append("<tr>")
        for column, cell in enumerate(row):
            names = " ".join(
                name for name, wanted in (("n", column >= numeric_from), ("t", last)) if wanted
            )
            css = f" class='{names}'" if names else ""
            text = _text(cell, decimal, blank_zero=column >= numeric_from and not last)
            out.append(f"<td{css}>{html.escape(text)}</td>")
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def to_html(report: ProjectReport, *, printed: str = "", decimal: str = ".") -> str:
    """Printable page: heading, summary, then every line person by person."""
    parts = [
        f"<html><head><meta charset='utf-8'><style>{_STYLE}</style></head><body>",
        "<h2>Heures par projet</h2>",
        f"<p>N° : {html.escape(selection_text(report))}</p>",
        f"<p>Période : {html.escape(period_text(report) or 'toute la fiche')}</p>",
    ]
    if printed:
        parts.append(f"<p>{html.escape(printed)}</p>")
    parts.append("<h3>Résumé</h3>")
    parts.append(
        _html_table(summary_table(report), numeric_from=1, total_row=True, decimal=decimal)
    )
    for person in report.people:
        hours = format_hours(person.hours).replace(".", decimal)
        parts.append(f"<h3>{html.escape(person.person)} · {hours} h</h3>")
        rows: Table = [["Date", "N° projet", "Désignation", "Heures"]]
        rows.extend(
            [weekday_text(line.day), line.number, line_designation(line), line.hours]
            for line in person.lines
        )
        parts.append(_html_table(rows, numeric_from=3, total_row=False, decimal=decimal))
    if report.unsplit:
        parts.append("<h3>À répartir (non compté)</h3>")
        rows = [["Personne", "Date", "N° projet", "Désignation", "Heures"]]
        rows.extend(
            [line.person, weekday_text(line.day), line.number, line_designation(line), line.hours]
            for line in report.unsplit
        )
        parts.append(_html_table(rows, numeric_from=4, total_row=False, decimal=decimal))
    parts.append("</body></html>")
    return "".join(parts)


# -- overview ----------------------------------------------------------------

OVERVIEW_TITLE: Final = "Heures par projet · vue globale"
OVERVIEW_LEAD: Final = 3
"""Columns before the people: number, designation, client."""


def overview_table(overview: ProjectOverview) -> Table:
    """Numbers against people, a total on each side; the header row comes first."""
    sheets = [sheet for sheet, _name in overview.people]
    table: Table = [
        ["N° projet", "Désignation", "Client", *(name for _sheet, name in overview.people), TOTAL]
    ]
    table.extend(
        [
            row.number,
            row.designation,
            row.client,
            *(row.hours_of(sheet) for sheet in sheets),
            row.hours,
        ]
        for row in overview.rows
    )
    table.append([TOTAL, "", "", *(overview.hours_of(sheet) for sheet in sheets), overview.total])
    return table


def filter_text(wanted: OverviewFilter) -> str:
    """``désignation « t2 » · client « aig »``; empty with no filter."""
    parts = []
    if wanted.designation.strip():
        parts.append(f"désignation « {wanted.designation.strip()} »")
    if wanted.client.strip():
        parts.append(f"client « {wanted.client.strip()} »")
    return " · ".join(parts)


def overview_period_text(overview: ProjectOverview) -> str:
    if overview.start is None or overview.end is None:
        return "toute la fiche"
    return f"du {day_text(overview.start)} au {day_text(overview.end)}"


def left_out_text(count: int) -> str:
    """``2 lignes décochées, non comptées``; empty when every row counts."""
    if not count:
        return ""
    return (
        "1 ligne décochée, non comptée" if count == 1 else f"{count} lignes décochées, non comptées"
    )


def _overview_heading(
    overview: ProjectOverview, wanted: OverviewFilter, printed: str, left_out: int = 0
) -> list[str]:
    heading = [OVERVIEW_TITLE, f"Période : {overview_period_text(overview)}"]
    if filter_text(wanted):
        heading.append(f"Filtre : {filter_text(wanted)}")
    if left_out:
        # A total that leaves rows out must say so to whoever reads the page later.
        heading.append(left_out_text(left_out).capitalize())
    if printed:
        heading.append(printed)
    return heading


def overview_csv(overview: ProjectOverview, decimal: str = ".", delimiter: str = ";") -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    for row in overview_table(overview):
        writer.writerow([_text(cell, decimal) for cell in row])
    return buffer.getvalue()


def write_overview_csv(overview: ProjectOverview, path: Path, decimal: str = ".") -> None:
    path.write_text(overview_csv(overview, decimal), encoding="utf-8-sig", newline="")


def write_overview_xlsx(
    overview: ProjectOverview,
    path: Path,
    *,
    wanted: OverviewFilter | None = None,
    printed: str = "",
    left_out: int = 0,
) -> None:
    """Write a new workbook with the overview as shown: hours are numbers there."""
    workbook = Workbook()
    default = workbook.active
    sheet = workbook.create_sheet("Vue globale")
    if default is not None:
        workbook.remove(default)
    heading = _overview_heading(overview, wanted or OverviewFilter(), printed, left_out)
    for index, text in enumerate(heading, start=1):
        cell = sheet.cell(row=index, column=1, value=text)
        if index == 1:
            cell.font = Font(bold=True, size=14)
    table = overview_table(overview)
    first_row = len(heading) + 2
    _fill_sheet(sheet, table, first_row=first_row, hours_from=OVERVIEW_LEAD + 1)
    for cell in sheet[first_row + len(table) - 1]:
        cell.font = Font(bold=True)
    _fit_columns(sheet, [table])
    sheet.freeze_panes = sheet.cell(row=first_row + 1, column=2)
    workbook.save(path)


def overview_html(
    overview: ProjectOverview,
    *,
    wanted: OverviewFilter | None = None,
    printed: str = "",
    decimal: str = ".",
    left_out: int = 0,
) -> str:
    """Printable page of the overview as shown."""
    title, *lines = _overview_heading(overview, wanted or OverviewFilter(), printed, left_out)
    parts = [
        f"<html><head><meta charset='utf-8'><style>{_STYLE}</style></head><body>",
        f"<h2>{html.escape(title)}</h2>",
    ]
    parts.extend(f"<p>{html.escape(line)}</p>" for line in lines)
    parts.append("<p>&nbsp;</p>")
    parts.append(
        _html_table(
            overview_table(overview), numeric_from=OVERVIEW_LEAD, total_row=True, decimal=decimal
        )
    )
    parts.append("</body></html>")
    return "".join(parts)
