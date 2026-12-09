"""Points to check on a timesheet (« points à vérifier »): nothing is ever blocked.

A day over 14 h, day work inside the rest of a
night, a night outside the rules, a line the import could not read cleanly. The person
fixes them in the ledger; the list only points at them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Final

from projectflow.core.heures.models import PersonSheet, TimeEntry, format_hours
from projectflow.core.heures.nights import day_window, night_problem, overflow_text
from projectflow.core.heures.projects import ProjectDirectory
from projectflow.core.heures.weeks import summarize

MAX_DAY_HOURS: Final = 14.0


class IssueKind(StrEnum):
    LONG_DAY = "long_day"
    REST = "rest"
    NIGHT = "night"
    IMPORT = "import"


@dataclass(frozen=True, slots=True)
class Issue:
    day: date
    kind: IssueKind
    text: str
    entry_id: str = ""
    """The line to show, empty for a whole day."""


def _entry_issues(entry: TimeEntry) -> list[Issue]:
    issues: list[Issue] = []
    if entry.issue:
        issues.append(Issue(entry.day, IssueKind.IMPORT, entry.issue, entry.entry_id))
    # A line without number, or with a number no dossier matches, is fine as typed.
    if entry.night is not None:
        problem = night_problem(entry.day, entry.night)
        if problem is not None:
            issues.append(Issue(entry.day, IssueKind.NIGHT, problem, entry.entry_id))
    return issues


def sheet_issues(sheet: PersonSheet, projects: ProjectDirectory | None = None) -> list[Issue]:
    """Every point to check, in day order (``projects`` is kept for callers, unused)."""
    del projects
    issues: list[Issue] = []
    for entry in sheet.entries:
        issues.extend(_entry_issues(entry))
    issues.extend(_day_issues(sheet))
    return sorted(issues, key=lambda issue: issue.day)


def _day_issues(sheet: PersonSheet) -> Iterable[Issue]:
    nights = [entry for entry in sheet.entries if entry.night is not None]
    for week in summarize(sheet):
        for day in week.days:
            if day.total > MAX_DAY_HOURS:
                yield Issue(
                    day.day,
                    IssueKind.LONG_DAY,
                    f"Journée de {format_hours(day.total)} h (plus de 14 h)",
                )
            if not nights:
                continue
            window = day_window(day.day, nights)
            worked = day.day_hours
            if window.limited and worked > window.hours:
                yield Issue(day.day, IssueKind.REST, overflow_text(window, worked))
