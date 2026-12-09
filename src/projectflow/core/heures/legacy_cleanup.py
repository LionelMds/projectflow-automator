"""A cleaned copy of an old Excel timesheet, in its own layout, plus the list of changes.

The source workbook is never written. The copy keeps every block, formula, total and
style: only the cells of the lines change (values and number formats, through
``CellEdits``), with the same rules as the import:

* column A holds a real date of the block's week (the week a line is written in
  counts), shown ``dd/mm/yy``; a line without date gets the day of the line above;
* the night marker ``(jour)`` / ``(nuit)`` moves from the date to the start of the
  description, so the date cell stays a date;
* column B holds the project number as a number (``5093``, not the text ``"5093"``),
  codes in one spelling (``CONGE``, ``FERIE``, ``ABSENT``, ``ATELIER``); a cell with
  several numbers keeps the first and the others go to free lines of the same block,
  the hours shared equally;
* column D holds hours as numbers; a text that is no number goes to the description.

Nothing else is touched: the HS column, the totals and the rows outside the blocks.
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Final

from projectflow.core.excel_patch import CellEdits
from projectflow.core.heures.codes import EntryCode, fold, parse_code
from projectflow.core.heures.legacy_import import (
    _Block,
    _is_legacy_sheet,
    _RawLine,
    parse_blocks,
    project_numbers,
    split_hours,
)
from projectflow.core.heures.models import format_hours
from projectflow.core.heures.weeks import monday_of
from projectflow.core.heures.workbook import (
    SKIPPED_SHEETS,
    TimesheetError,
    read_number,
    read_text,
)

DATE_FORMAT: Final = "dd/mm/yy;@"
"""The date format most cells of the old sheets already use."""
TEXT_FORMAT: Final = "@"
GENERAL: Final = "General"
CODE_SPELLINGS: Final = {
    EntryCode.CONGE: "CONGE",
    EntryCode.FERIE: "FERIE",
    EntryCode.ABSENT: "ABSENT",
    EntryCode.ATELIER: "ATELIER",
}


@dataclass(frozen=True, slots=True)
class Change:
    sheet: str
    cell: str
    before: str
    after: str
    reason: str


@dataclass(slots=True)
class CleanupReport:
    changes: list[Change] = field(default_factory=list)
    not_done: list[str] = field(default_factory=list)

    def count(self, sheet: str) -> int:
        return sum(1 for change in self.changes if change.sheet == sheet)


def _shown(value: object) -> str:
    if isinstance(value, datetime):
        return f"{value:%d.%m.%Y}"
    if value is None:
        return ""
    if isinstance(value, float):
        return format_hours(value)
    return str(value)


class _SheetCleaner:
    def __init__(self, worksheet: Any, report: CleanupReport) -> None:  # noqa: ANN401
        self._ws = worksheet
        self._report = report
        self._name = str(worksheet.title)

    def _set(self, row: int, column: str, value: object, number_format: str, reason: str) -> None:
        cell = self._ws[f"{column}{row}"]
        same_value = cell.value == value and type(cell.value) is type(value)
        if same_value and cell.number_format == number_format:
            return
        before = _shown(cell.value)
        cell.value = value
        cell.number_format = number_format
        after = _shown(value)
        if before != after or not same_value:
            self._report.changes.append(Change(self._name, f"{column}{row}", before, after, reason))

    def clean(self, rows: Sequence[Sequence[Any]]) -> None:
        for block in parse_blocks(rows):
            free = _free_rows(block, rows)
            for line in block.lines:
                self._clean_line(line, block, free)
            self._clean_empty_days(block, rows)

    def _clean_empty_days(self, block: _Block, rows: Sequence[Sequence[Any]]) -> None:
        """Dates alone on a row (days left empty): back in the week, ``dd/mm/yy``."""
        if block.monday is None or not block.total_row:
            return
        used = {line.row for line in block.lines}
        for row in range(block.header_row + 1, block.total_row):
            value = rows[row - 1][0] if row - 1 < len(rows) and rows[row - 1] else None
            if row in used or not isinstance(value, datetime):
                continue
            day = value.date()
            if monday_of(day) != block.monday:
                day = block.monday + timedelta(days=day.weekday())
            stamp = datetime(day.year, day.month, day.day)  # noqa: DTZ001 - a calendar day
            self._set(row, "A", stamp, DATE_FORMAT, "date du jour vide remise en forme")

    def _clean_line(self, line: _RawLine, block: _Block, free: list[int]) -> None:
        row, day = line.row, line.day
        if day is None:
            return
        stamp = datetime(day.year, day.month, day.day)  # noqa: DTZ001 - a calendar day
        reason = "; ".join(fix for fix in line.fixes if fix.startswith(("Date", "Ligne"))) or (
            "date au format jour/mois/année"
        )
        self._set(row, "A", stamp, DATE_FORMAT, reason)
        description = line.description
        if line.shift and not fold(description).startswith(f"({line.shift})"):
            description = f"({line.shift}) {description}".strip()
            self._set(row, "C", description, GENERAL, "repère jour/nuit déplacé en description")
        elif fold(line.hours_text) and read_number(line.hours_text) is None:
            self._set(row, "C", description, GENERAL, "texte des heures déplacé en description")
        self._clean_hours(line)
        self._clean_reference(line, block, free, stamp, description)

    def _clean_hours(self, line: _RawLine) -> None:
        if not line.hours_text:
            return
        cell = self._ws[f"D{line.row}"]
        number_format = GENERAL if cell.number_format == TEXT_FORMAT else cell.number_format
        value: float | int = line.hours
        if float(value).is_integer():
            value = int(value)
        self._set(line.row, "D", value, number_format, "heures en nombre")

    def _clean_reference(
        self,
        line: _RawLine,
        block: _Block,
        free: list[int],
        stamp: datetime,
        description: str,
    ) -> None:
        reference = line.reference
        if not reference:
            return
        code = parse_code(reference)
        if code is not None and code in CODE_SPELLINGS:
            reason = (
                "absence tapée dans les heures"
                if fold(line.hours_text).startswith("abs")
                else "code en une orthographe"
            )
            self._set(line.row, "B", CODE_SPELLINGS[code], GENERAL, reason)
            return
        numbers = project_numbers(reference)
        if not numbers:
            return
        if len(numbers) > 1:
            if len(free) < len(numbers) - 1:
                self._report.not_done.append(
                    f"{self._name} ligne {line.row} : « {reference} », pas assez de lignes "
                    f"libres dans la semaine {block.number} pour partager les heures"
                )
                return
            shares = split_hours(line.hours, len(numbers))
            reason = f"« {reference} » partagé : " + ", ".join(
                f"{n} {format_hours(h)} h" for n, h in zip(numbers, shares, strict=True)
            )
            self._set(line.row, "B", _number(numbers[0]), GENERAL, reason)
            self._set(line.row, "D", _hours_value(shares[0]), GENERAL, reason)
            for number, share in zip(numbers[1:], shares[1:], strict=True):
                target = free.pop(0)
                self._set(target, "A", stamp, DATE_FORMAT, reason)
                self._set(target, "B", _number(number), GENERAL, reason)
                self._set(target, "C", description, GENERAL, reason)
                self._set(target, "D", _hours_value(share), GENERAL, reason)
            return
        self._set(line.row, "B", _number(numbers[0]), GENERAL, "n° de projet en nombre")


def _number(text: str) -> int | str:
    return int(text) if text.isdigit() else text


def _hours_value(hours: float) -> int | float:
    return int(hours) if float(hours).is_integer() else hours


def _free_rows(block: _Block, rows: Sequence[Sequence[Any]]) -> list[int]:
    """Empty rows of the block, between its header and its total, top first."""
    if not block.total_row:
        return []
    free = []
    for row in range(block.header_row + 1, block.total_row):
        values = rows[row - 1] if row - 1 < len(rows) else []
        if all(read_text(values[c]) == "" for c in range(min(4, len(values)))):
            free.append(row)
    return free


def clean_workbook(source: Path, target: Path) -> CleanupReport:
    """Write a cleaned copy of the old workbook ``source`` at ``target`` (must not exist)."""
    from openpyxl import load_workbook  # noqa: PLC0415

    if target.exists():
        raise TimesheetError(f"Le fichier existe déjà : {target}")
    if source.resolve() == target.resolve():
        raise TimesheetError("La copie doit être un autre fichier que l'original.")
    shutil.copy2(source, target)
    report = CleanupReport()
    workbook = load_workbook(target)
    try:
        for worksheet in workbook.worksheets:
            if fold(worksheet.title) in SKIPPED_SHEETS:
                continue
            rows = [list(row) for row in worksheet.iter_rows(values_only=True)]
            if not _is_legacy_sheet(rows):
                continue
            edits = CellEdits(worksheet)
            _SheetCleaner(worksheet, report).clean(rows)
            edits.save(target)
    finally:
        workbook.close()
    return report


def write_report(report: CleanupReport, path: Path) -> None:
    """Write the list of changes as a workbook: one row per changed cell."""
    from openpyxl import Workbook  # noqa: PLC0415

    workbook = Workbook()
    sheet = workbook.active
    if sheet is None:  # pragma: no cover - openpyxl always creates one sheet
        sheet = workbook.create_sheet()
    sheet.title = "Modifications"
    sheet.append(["Personne", "Cellule", "Avant", "Après", "Raison"])
    for change in report.changes:
        sheet.append([change.sheet, change.cell, change.before, change.after, change.reason])
    for column, width in zip("ABCDE", (14, 9, 26, 26, 70), strict=True):
        sheet.column_dimensions[column].width = width
    sheet.auto_filter.ref = f"A1:E{len(report.changes) + 1}"
    sheet.freeze_panes = "A2"
    if report.not_done:
        missing = workbook.create_sheet("Non fait")
        for text in report.not_done:
            missing.append([text])
    workbook.save(path)


__all__ = ["Change", "CleanupReport", "clean_workbook", "write_report"]
