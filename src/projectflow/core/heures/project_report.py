"""Hours of everyone on one or several project numbers (« Heures par projet »).

Read only: the report is computed from the timesheets as they are loaded, it never
writes into them. A selection holds one number or several (a site often has more than
one), optionally with their sub-projects (``5293`` then also takes ``5293-2``) and a
period. The result keeps every line, grouped by person then by the number written, so
that the totals can always be traced back to what was typed.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any, Final, TypeVar

from projectflow.core.heures.codes import EntryCode, fold
from projectflow.core.heures.models import PersonSheet, TimeEntry, round_hours
from projectflow.core.heures.projects import ProjectDirectory, looks_like_number, short_number

_SEPARATORS: Final = re.compile(r"[\s/,;+&]+")
_DIGITS: Final = re.compile(r"\d+")
_Item = TypeVar("_Item")


def _natural(number: str) -> tuple[int, ...]:
    """``5293-10`` after ``5293-2``: the figures of a number, to sort it as one reads it."""
    return tuple(int(part) for part in _DIGITS.findall(number))


def _sorted(
    items: Iterable[_Item],
    key: Callable[[_Item], Any],
    *,
    descending: bool = False,
    blank: Callable[[_Item], bool] | None = None,
) -> tuple[_Item, ...]:
    """Sort for a column the reader clicked: blanks last either way, ties left as they were."""
    items = tuple(items)
    filled = [item for item in items if blank is None or not blank(item)]
    empty = [item for item in items if blank is not None and blank(item)]
    return (*sorted(filled, key=key, reverse=descending), *empty)


def number_key(number: str) -> str:
    """Key two spellings of a number share: ``2026-5293``, ``5293 `` -> ``5293``."""
    return short_number(number.strip()).casefold()


def parse_numbers(text: str) -> tuple[str, ...]:
    """Read the numbers typed in one box: spaces, commas, slashes... separate them.

    ``5031 / 4952, 2026-5034`` -> ``("5031", "4952", "5034")``; a number given twice is
    kept once, in the order typed.
    """
    found: dict[str, str] = {}
    for part in _SEPARATORS.split(text.strip()):
        if part:
            found.setdefault(number_key(part), short_number(part))
    return tuple(found.values())


def written_numbers(project: str) -> tuple[str, ...]:
    """Return the numbers a line carries: one as a rule, several in old Excel cells.

    ``5031 / 4952 /5034`` holds three; ``5293 bis`` holds one (``5293``); a text with no
    number in it is taken whole.
    """
    text = project.strip()
    if not text:
        return ()
    numbers = tuple(part for part in _SEPARATORS.split(text) if looks_like_number(part))
    if not numbers:
        return (text,)
    return tuple(dict.fromkeys(short_number(number) for number in numbers))


@dataclass(frozen=True, slots=True)
class ProjectSelection:
    numbers: tuple[str, ...] = ()
    with_subprojects: bool = True
    start: date | None = None
    end: date | None = None

    @property
    def is_empty(self) -> bool:
        return not self.numbers

    def covers(self, day: date) -> bool:
        return (self.start is None or day >= self.start) and (self.end is None or day <= self.end)

    def takes(self, number: str) -> bool:
        """Whether ``number`` is one of the selection, or a sub-project of one."""
        key = number_key(number)
        for wanted in self.numbers:
            wanted_key = number_key(wanted)
            if key == wanted_key:
                return True
            if self.with_subprojects and key.startswith(f"{wanted_key}-"):
                return True
        return False


@dataclass(frozen=True, slots=True)
class ReportLine:
    """One timesheet line of the report."""

    sheet: str
    """Worksheet name of the person (« Sébastien »)."""
    person: str
    """Full name when the sheet has one."""
    day: date
    number: str
    designation: str
    hours: float
    night: bool = False


def _total(lines: Iterable[ReportLine]) -> float:
    return round_hours(sum(line.hours for line in lines))


REPORT_NAME: Final = "name"
REPORT_DESIGNATION: Final = "designation"
REPORT_HOURS: Final = "hours"
REPORT_COLUMNS: Final = (REPORT_NAME, REPORT_DESIGNATION, REPORT_HOURS)
"""Columns of the report as shown: person, number or day; designation; hours."""


@dataclass(frozen=True, slots=True)
class NumberHours:
    number: str
    designation: str
    lines: tuple[ReportLine, ...]

    @property
    def hours(self) -> float:
        return _total(self.lines)


@dataclass(frozen=True, slots=True)
class PersonHours:
    sheet: str
    person: str
    numbers: tuple[NumberHours, ...]

    @property
    def lines(self) -> tuple[ReportLine, ...]:
        return tuple(line for number in self.numbers for line in number.lines)

    @property
    def hours(self) -> float:
        return _total(self.lines)

    def hours_on(self, number: str) -> float:
        return _total(line for line in self.lines if line.number == number)


@dataclass(frozen=True, slots=True)
class ProjectReport:
    selection: ProjectSelection
    people: tuple[PersonHours, ...] = ()
    unsplit: tuple[ReportLine, ...] = ()
    """Lines whose cell holds several numbers: their hours cannot be shared out, so they
    are listed apart and counted nowhere."""

    @property
    def lines(self) -> tuple[ReportLine, ...]:
        """Every counted line, person after person, oldest first."""
        return tuple(line for person in self.people for line in person.lines)

    @property
    def total(self) -> float:
        return _total(self.lines)

    @property
    def numbers(self) -> tuple[str, ...]:
        """The numbers found, those of the selection first, in its order."""
        found = {line.number for line in self.lines}
        order = {number_key(number): rank for rank, number in enumerate(self.selection.numbers)}

        def rank(number: str) -> tuple[int, str]:
            key = number_key(number)
            base = min(
                (
                    order[wanted]
                    for wanted in order
                    if key == wanted or key.startswith(f"{wanted}-")
                ),
                default=len(order),
            )
            return base, key

        return tuple(sorted(found, key=rank))

    def hours_on(self, number: str) -> float:
        return _total(line for line in self.lines if line.number == number)

    @property
    def first_day(self) -> date | None:
        return min((line.day for line in self.lines), default=None)

    @property
    def last_day(self) -> date | None:
        return max((line.day for line in self.lines), default=None)

    @property
    def is_empty(self) -> bool:
        return not self.people and not self.unsplit

    def ordered(self, column: str | None, *, descending: bool = False) -> ProjectReport:
        """Sort every level by one column of the report; None gives it back as built.

        The first column sorts each level by what it shows there: people by name, numbers
        as numbers, lines by day. A person has no designation, so that column leaves the
        people where they are.
        """
        if column is None:
            return self
        people = tuple(
            replace(
                person,
                numbers=tuple(
                    replace(
                        number, lines=_ordered_lines(number.lines, column, descending=descending)
                    )
                    for number in _ordered_numbers(person.numbers, column, descending=descending)
                ),
            )
            for person in _ordered_people(self.people, column, descending=descending)
        )
        return replace(
            self, people=people, unsplit=_ordered_lines(self.unsplit, column, descending=descending)
        )


def _ordered_people(
    people: tuple[PersonHours, ...], column: str, *, descending: bool
) -> tuple[PersonHours, ...]:
    if column == REPORT_NAME:
        return _sorted(people, lambda person: fold(person.person), descending=descending)
    if column == REPORT_HOURS:
        return _sorted(people, lambda person: person.hours, descending=descending)
    return people


def _ordered_numbers(
    numbers: tuple[NumberHours, ...], column: str, *, descending: bool
) -> tuple[NumberHours, ...]:
    if column == REPORT_HOURS:
        return _sorted(numbers, lambda number: number.hours, descending=descending)
    if column == REPORT_DESIGNATION:
        return _sorted(
            numbers,
            lambda number: fold(number.designation),
            descending=descending,
            blank=lambda number: not fold(number.designation),
        )
    return _sorted(numbers, lambda number: _natural(number.number), descending=descending)


def _ordered_lines(
    lines: tuple[ReportLine, ...], column: str, *, descending: bool
) -> tuple[ReportLine, ...]:
    if column == REPORT_HOURS:
        return _sorted(lines, lambda line: line.hours, descending=descending)
    if column == REPORT_DESIGNATION:
        return _sorted(
            lines,
            lambda line: fold(line.designation),
            descending=descending,
            blank=lambda line: not fold(line.designation),
        )
    return _sorted(lines, lambda line: (line.day, line.night), descending=descending)


def _designation(entry: TimeEntry, number: str, projects: ProjectDirectory | None) -> str:
    typed = entry.designation.strip()
    if typed or projects is None:
        return typed
    return projects.designation(number)


def _line(
    sheet: PersonSheet, entry: TimeEntry, number: str, projects: ProjectDirectory | None
) -> ReportLine:
    return ReportLine(
        sheet=sheet.sheet_name,
        person=sheet.title,
        day=entry.day,
        number=number,
        designation=_designation(entry, number, projects),
        hours=round_hours(entry.hours),
        night=entry.is_night,
    )


def build_report(
    sheets: Sequence[PersonSheet],
    selection: ProjectSelection,
    projects: ProjectDirectory | None = None,
) -> ProjectReport:
    """Gather the hours typed on the numbers of ``selection``, person by person.

    A line with no hours is left out. A line whose cell holds several numbers, one of
    them wanted, goes to ``unsplit``: nobody can tell how its hours are shared.
    """
    if selection.is_empty:
        return ProjectReport(selection)
    people: list[PersonHours] = []
    unsplit: list[ReportLine] = []
    for sheet in sheets:
        by_number: dict[str, list[ReportLine]] = {}
        for entry in sheet.entries:
            if entry.code is not None or not entry.hours or not selection.covers(entry.day):
                continue
            numbers = written_numbers(entry.project)
            wanted = [number for number in numbers if selection.takes(number)]
            if not wanted:
                continue
            if len(numbers) > 1:
                unsplit.append(_line(sheet, entry, " / ".join(numbers), projects))
                continue
            by_number.setdefault(wanted[0], []).append(_line(sheet, entry, wanted[0], projects))
        if not by_number:
            continue
        people.append(
            PersonHours(
                sheet=sheet.sheet_name,
                person=sheet.title,
                numbers=tuple(
                    NumberHours(
                        number=number,
                        designation=projects.designation(number) if projects is not None else "",
                        lines=tuple(sorted(lines, key=lambda line: (line.day, line.night))),
                    )
                    for number, lines in sorted(
                        by_number.items(), key=lambda item: number_key(item[0])
                    )
                ),
            )
        )
    return ProjectReport(
        selection, tuple(people), tuple(sorted(unsplit, key=lambda line: (line.day, line.sheet)))
    )


# -- overview: every project against everyone --------------------------------

WORKSHOP_ROW: Final = "ATELIER"
NO_NUMBER_ROW: Final = "(sans n°)"
SEVERAL_NUMBERS: Final = "Plusieurs n° dans la même case"
NO_NUMBER_LABEL: Final = "Lignes sans n° de projet"
OVERVIEW_NUMBER: Final = "number"
OVERVIEW_DESIGNATION: Final = "designation"
OVERVIEW_CLIENT: Final = "client"
OVERVIEW_PERSON: Final = "person"
OVERVIEW_TOTAL: Final = "total"


@dataclass(frozen=True, slots=True)
class OverviewColumn:
    """One column of the overview; ``sheet`` names the person of an hours column."""

    kind: str
    sheet: str = ""

    @property
    def is_hours(self) -> bool:
        return self.kind in (OVERVIEW_PERSON, OVERVIEW_TOTAL)


@dataclass(frozen=True, slots=True)
class OverviewFilter:
    """Words looked for, each box in its own column; every word typed must be there."""

    designation: str = ""
    client: str = ""

    @property
    def is_empty(self) -> bool:
        return not (fold(self.designation) or fold(self.client))


@dataclass(frozen=True, slots=True)
class OverviewRow:
    number: str
    designation: str
    client: str
    by_sheet: tuple[tuple[str, float], ...]
    """Hours of each person on this number, by worksheet name."""
    is_project: bool = True
    """False for the workshop, the lines with no number and the cells holding several."""

    @property
    def hours(self) -> float:
        return round_hours(sum(hours for _sheet, hours in self.by_sheet))

    def hours_of(self, sheet: str) -> float:
        return round_hours(sum(hours for name, hours in self.by_sheet if name == sheet))

    def matches(self, wanted: OverviewFilter) -> bool:
        return _holds(self.designation, wanted.designation) and _holds(self.client, wanted.client)


def _holds(text: str, typed: str) -> bool:
    haystack = fold(text)
    return all(word in haystack for word in fold(typed).split())


@dataclass(frozen=True, slots=True)
class ProjectOverview:
    """Hours typed on every number, one row per number and one column per person."""

    rows: tuple[OverviewRow, ...] = ()
    people: tuple[tuple[str, str], ...] = ()
    """``(worksheet name, full name)`` of the people with hours in the rows, in sheet order."""
    start: date | None = None
    end: date | None = None

    @property
    def total(self) -> float:
        return round_hours(sum(row.hours for row in self.rows))

    def hours_of(self, sheet: str) -> float:
        return round_hours(sum(row.hours_of(sheet) for row in self.rows))

    @property
    def numbers(self) -> tuple[str, ...]:
        """Numbers of the true projects shown, to ask for their detail."""
        return tuple(row.number for row in self.rows if row.is_project)

    @property
    def columns(self) -> tuple[OverviewColumn, ...]:
        """The columns as laid out: number, designation, client, everyone, total."""
        return (
            OverviewColumn(OVERVIEW_NUMBER),
            OverviewColumn(OVERVIEW_DESIGNATION),
            OverviewColumn(OVERVIEW_CLIENT),
            *(OverviewColumn(OVERVIEW_PERSON, sheet) for sheet, _name in self.people),
            OverviewColumn(OVERVIEW_TOTAL),
        )

    def ordered(
        self, column: OverviewColumn | None, *, descending: bool = False
    ) -> ProjectOverview:
        """Sort the rows by one column; None gives them back as built.

        Empty cells go last either way, as a spreadsheet does: sorting someone's hours
        upwards must not open on a screen of blanks. Rows with no true number (workshop,
        lines without number) are the blanks of the number column.
        """
        if column is None:
            return self
        rows = self.rows
        if column.kind == OVERVIEW_NUMBER:
            rows = _sorted(
                rows,
                lambda row: _natural(row.number),
                descending=descending,
                blank=lambda row: not row.is_project,
            )
        elif column.kind == OVERVIEW_DESIGNATION:
            rows = _sorted(
                rows,
                lambda row: fold(row.designation),
                descending=descending,
                blank=lambda row: not fold(row.designation),
            )
        elif column.kind == OVERVIEW_CLIENT:
            rows = _sorted(
                rows,
                lambda row: fold(row.client),
                descending=descending,
                blank=lambda row: not fold(row.client),
            )
        elif column.kind == OVERVIEW_PERSON:
            rows = _sorted(
                rows,
                lambda row: row.hours_of(column.sheet),
                descending=descending,
                blank=lambda row: not row.hours_of(column.sheet),
            )
        else:
            rows = _sorted(rows, lambda row: row.hours, descending=descending)
        return replace(self, rows=rows)

    def without(self, numbers: Collection[str]) -> ProjectOverview:
        """Leave out the rows of ``numbers`` (those the reader unchecked) and count again.

        People with no hours left go too, as under a filter.
        """
        if not numbers:
            return self
        rows = tuple(row for row in self.rows if row.number not in numbers)
        present = {sheet for row in rows for sheet, hours in row.by_sheet if hours}
        people = tuple(person for person in self.people if person[0] in present)
        return replace(self, rows=rows, people=people)

    def filtered(self, wanted: OverviewFilter) -> ProjectOverview:
        """Keep the rows holding the words typed, and the people who worked on them."""
        if wanted.is_empty:
            return self
        rows = tuple(row for row in self.rows if row.matches(wanted))
        present = {sheet for row in rows for sheet, hours in row.by_sheet if hours}
        people = tuple(person for person in self.people if person[0] in present)
        return ProjectOverview(rows, people, self.start, self.end)


def _overview_key(entry: TimeEntry) -> tuple[str, bool] | None:
    """Row of a line and whether it is a true project; None for an absence."""
    if entry.code is not None:
        return (WORKSHOP_ROW, False) if entry.code is EntryCode.ATELIER else None
    numbers = written_numbers(entry.project)
    if not numbers:
        return NO_NUMBER_ROW, False
    if len(numbers) > 1:
        return " / ".join(numbers), False
    return numbers[0], looks_like_number(numbers[0])


def _describe(
    row: str, typed: str, projects: ProjectDirectory | None, *, is_project: bool
) -> tuple[str, str]:
    """Designation and client of a row; ``typed`` is what a line says of it."""
    if row == WORKSHOP_ROW:
        return "Atelier", ""
    if row == NO_NUMBER_ROW:
        # Lines of every kind end up here: what one of them says describes none of the others.
        return NO_NUMBER_LABEL, ""
    if not is_project:
        return SEVERAL_NUMBERS if " / " in row else typed, ""
    found = projects.find_or_base(row) if projects is not None else None
    if found is None:
        return typed, ""
    return found.designation or typed, found.client


def build_overview(
    sheets: Sequence[PersonSheet],
    projects: ProjectDirectory | None = None,
    *,
    start: date | None = None,
    end: date | None = None,
) -> ProjectOverview:
    """Cross every number written in the timesheets with the people who wrote it.

    Projects come newest first; the workshop, the lines with no number and the cells
    holding several numbers follow, so that the total is every hour worked. Absences
    (leave, sickness...) are no work and stay out.
    """
    period = ProjectSelection(start=start, end=end)
    hours: dict[str, dict[str, float]] = {}
    kinds: dict[str, bool] = {}
    typed: dict[str, str] = {}
    for sheet in sheets:
        for entry in sheet.entries:
            if not entry.hours or not period.covers(entry.day):
                continue
            key = _overview_key(entry)
            if key is None:
                continue
            row, is_project = key
            kinds[row] = is_project
            by_sheet = hours.setdefault(row, {})
            by_sheet[sheet.sheet_name] = by_sheet.get(sheet.sheet_name, 0.0) + entry.hours
            if entry.designation.strip():
                typed.setdefault(row, entry.designation.strip())

    def order(row: str) -> tuple[bool, int, tuple[int, ...], str]:
        # Newest project first, each followed by its sub-projects in their own order.
        parts = _natural(row) if kinds[row] else ()
        return not kinds[row], -parts[0] if parts else 0, parts[1:], row

    ordered = sorted(hours, key=order)
    rows = tuple(
        OverviewRow(
            number=row,
            designation=_describe(row, typed.get(row, ""), projects, is_project=kinds[row])[0],
            client=_describe(row, typed.get(row, ""), projects, is_project=kinds[row])[1],
            by_sheet=tuple((sheet, round_hours(value)) for sheet, value in hours[row].items()),
            is_project=kinds[row],
        )
        for row in ordered
    )
    present = {sheet for row in rows for sheet, _hours in row.by_sheet}
    people = tuple(
        (sheet.sheet_name, sheet.title) for sheet in sheets if sheet.sheet_name in present
    )
    return ProjectOverview(rows, people, start, end)
