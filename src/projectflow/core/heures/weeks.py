"""Weeks of a timesheet: day and week totals, gap to 40 h and the overtime balance.

Like the old sheets, a week runs Monday to Friday; Saturday and Sunday show only when
they hold lines. Only weeks with at least one line count in the overtime balance (the
old sheets lost 40 h for every week not filled yet).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.models import (
    VACATION_DAY_HOURS,
    WEEKLY_HOURS,
    PersonSheet,
    TimeEntry,
    round_hours,
)
from projectflow.core.heures.nights import split_night

WORKDAYS: Final = 5
DAYS_PER_WEEK: Final = 7


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def week_number(monday: date) -> int:
    return monday.isocalendar().week


@dataclass(frozen=True, slots=True)
class DaySummary:
    day: date
    entries: tuple[TimeEntry, ...]

    @property
    def total(self) -> float:
        return round_hours(sum(entry.hours for entry in self.entries))

    @property
    def day_hours(self) -> float:
        """Hours of the day's own work: neither nights nor paid days off."""
        return round_hours(
            sum(
                entry.hours
                for entry in self.entries
                if entry.night is None and entry.code in {None, EntryCode.ATELIER}
            )
        )


@dataclass(frozen=True, slots=True)
class WeekSummary:
    monday: date
    days: tuple[DaySummary, ...]
    balance: float
    """Overtime balance at the end of this week (carried-over balance included)."""
    counted: bool
    """Whether the week holds a line, so counts in the balance."""

    @property
    def number(self) -> int:
        return week_number(self.monday)

    @property
    def friday(self) -> date:
        return self.monday + timedelta(days=WORKDAYS - 1)

    @property
    def entries(self) -> tuple[TimeEntry, ...]:
        return tuple(entry for day in self.days for entry in day.entries)

    @property
    def total(self) -> float:
        return round_hours(sum(day.total for day in self.days))

    @property
    def delta(self) -> float:
        return round_hours(self.total - WEEKLY_HOURS) if self.counted else 0.0

    @property
    def evening_hours(self) -> float:
        return round_hours(
            sum(split_night(e.night).evening for e in self.entries if e.night is not None)
        )

    @property
    def night_hours(self) -> float:
        return round_hours(
            sum(split_night(e.night).night for e in self.entries if e.night is not None)
        )


def week_days(monday: date, entries: Iterable[TimeEntry]) -> tuple[date, ...]:
    """Monday to Friday, plus Saturday and Sunday when they hold a line."""
    weekend = {entry.day for entry in entries if entry.day.weekday() >= WORKDAYS}
    days = [monday + timedelta(days=offset) for offset in range(WORKDAYS)]
    days.extend(sorted(day for day in weekend if monday_of(day) == monday))
    return tuple(days)


def summarize(
    sheet: PersonSheet, first: date | None = None, last: date | None = None
) -> tuple[WeekSummary, ...]:
    """Every week from ``first`` to ``last`` (default: the weeks of the sheet's lines)."""
    by_week: dict[date, list[TimeEntry]] = defaultdict(list)
    for entry in sheet.entries:
        by_week[monday_of(entry.day)].append(entry)
    mondays = set(by_week)
    if first is not None:
        mondays.add(monday_of(first))
    if last is not None:
        mondays.add(monday_of(last))
    if not mondays:
        return ()
    start, end = min(mondays), max(mondays)
    weeks: list[WeekSummary] = []
    balance = sheet.hs_report
    monday = start
    while monday <= end:
        entries = by_week.get(monday, [])
        by_day: dict[date, list[TimeEntry]] = defaultdict(list)
        for entry in entries:
            by_day[entry.day].append(entry)
        days = tuple(
            DaySummary(day=day, entries=tuple(by_day.get(day, ())))
            for day in week_days(monday, entries)
        )
        counted = bool(entries)
        week = WeekSummary(monday=monday, days=days, balance=0.0, counted=counted)
        balance = round_hours(balance + week.delta)
        weeks.append(WeekSummary(monday=monday, days=days, balance=balance, counted=counted))
        monday += timedelta(days=DAYS_PER_WEEK)
    return tuple(weeks)


def overtime_balance(sheet: PersonSheet) -> float:
    weeks = summarize(sheet)
    return weeks[-1].balance if weeks else round_hours(sheet.hs_report)


def vacation_used(entries: Iterable[TimeEntry]) -> float:
    """Vacation days taken: hours of « CONGÉ » lines over 8 h, to the quarter day."""
    hours = sum(entry.hours for entry in entries if entry.code is EntryCode.CONGE)
    return round(hours / VACATION_DAY_HOURS * 4) / 4


def vacation_left(sheet: PersonSheet) -> float:
    return round(sheet.vacation_days - vacation_used(sheet.entries), 2)


def week_of(weeks: Sequence[WeekSummary], day: date) -> WeekSummary | None:
    monday = monday_of(day)
    return next((week for week in weeks if week.monday == monday), None)
