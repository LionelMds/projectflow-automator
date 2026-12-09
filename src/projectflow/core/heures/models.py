"""Timesheet lines and sheets.

A line belongs to one day and carries a project number or a code, a designation and
its hours, exactly like a line of the old Excel sheet. A night line also keeps its
times: the night belongs to the evening it starts (``day``), its start and end are
counted in minutes from that evening's midnight (03:30 the next morning is 1650).
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Final

from projectflow.core.heures.codes import EntryCode
from projectflow.core.planning.walltime import MINUTES_PER_HOUR, WallTime, day_start

HOUR_STEP: Final = 0.25
"""Hours are kept to the quarter hour, as in the old sheets (9.25, 5.75...)."""
WEEKLY_HOURS: Final = 40.0
"""Hours of a normal week: the gap to it feeds the overtime balance (« solde HS »)."""
VACATION_DAY_HOURS: Final = 8.0


def new_entry_id() -> str:
    return uuid.uuid4().hex[:12]


def round_hours(value: float) -> float:
    """Round to the quarter hour; ``-0.0`` becomes ``0.0``."""
    return round(value / HOUR_STEP) * HOUR_STEP + 0.0


def format_hours(value: float) -> str:
    """``9.0`` -> ``9``, ``9.5`` -> ``9.5``, ``9.25`` -> ``9.25``."""
    text = f"{round_hours(value):.2f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


_HOURS_TEXT: Final = re.compile(r"^(\d{1,2})(?:\s*([h:.,])\s*(\d{0,2}))?\s*h?$", re.IGNORECASE)
MINUTES: Final = 60


def parse_hours(text: str) -> float | None:
    """Read hours as people type them: ``8``, ``8,5``, ``8.5``, ``8h30``, ``8:30``, ``8 h``.

    After ``h`` or ``:`` the digits are minutes; after a comma or a point, a decimal.
    None for anything else.
    """
    match = _HOURS_TEXT.match(text.strip())
    if match is None:
        return None
    whole, separator, rest = int(match[1]), match[2] or "", match[3] or ""
    if not rest:
        return float(whole)
    if separator.lower() in {"h", ":"}:
        minutes = int(rest.ljust(2, "0")) if len(rest) == 1 else int(rest)
        return whole + minutes / MINUTES if minutes < MINUTES else None
    return float(f"{whole}.{rest}")


def format_signed(value: float) -> str:
    """``4.5`` -> ``+4.5``, ``-32`` -> ``32`` after a true minus sign, ``0`` -> ``0``."""
    rounded = round_hours(value)
    if rounded > 0:
        return f"+{format_hours(rounded)}"
    if rounded < 0:
        return f"\N{MINUS SIGN}{format_hours(-rounded)}"
    return "0"


@dataclass(frozen=True, slots=True)
class NightSpan:
    """Times of a night: minutes from the evening's midnight, pause not paid."""

    start: int
    end: int
    pause: int = 0

    @property
    def elapsed(self) -> int:
        return self.end - self.start

    @property
    def worked_minutes(self) -> int:
        return max(self.elapsed - self.pause, 0)

    @property
    def hours(self) -> float:
        return round_hours(self.worked_minutes / MINUTES_PER_HOUR)

    def wall_span(self, day: date) -> tuple[WallTime, WallTime]:
        base = day_start(day)
        return base + self.start, base + self.end


@dataclass(frozen=True, slots=True)
class TimeEntry:
    day: date
    project: str = ""
    """Project number as written (``2026-5022`` or the short ``5022``), empty with a code."""
    code: EntryCode | None = None
    designation: str = ""
    """Free text typed over the project's designation; empty shows the project's own."""
    hours: float = 0.0
    night: NightSpan | None = None
    issue: str = ""
    """Why the line needs a look (set by the import), empty when it is fine."""
    entry_id: str = field(default_factory=new_entry_id)

    @property
    def designation_custom(self) -> bool:
        return bool(self.designation.strip())

    @property
    def is_night(self) -> bool:
        return self.night is not None

    @property
    def is_blank(self) -> bool:
        return (
            not self.project.strip()
            and self.code is None
            and not self.designation.strip()
            and not self.hours
            and self.night is None
        )

    def with_changes(self, **changes: object) -> TimeEntry:
        return replace(self, **changes)  # type: ignore[arg-type]


@dataclass(frozen=True, slots=True)
class PersonSheet:
    sheet_name: str
    """Short name, also the worksheet's name (« Sébastien »)."""
    full_name: str = ""
    hs_report: float = 0.0
    """Overtime balance carried over from the previous year."""
    vacation_days: float = 0.0
    """Vacation days of the year (« solde vacances »)."""
    entries: tuple[TimeEntry, ...] = ()

    @property
    def title(self) -> str:
        return self.full_name.strip() or self.sheet_name

    def with_entries(self, entries: Iterable[TimeEntry]) -> PersonSheet:
        return replace(self, entries=sort_entries(entries))

    def upsert(self, entry: TimeEntry) -> PersonSheet:
        """Put ``entry`` in place of the line with its id (keeping its place), else add it.

        A line edited in the ledger must not move below the other lines of its day.
        """
        if entry.is_blank:
            return self.remove(entry.entry_id)
        if any(item.entry_id == entry.entry_id for item in self.entries):
            return self.with_entries(
                entry if item.entry_id == entry.entry_id else item for item in self.entries
            )
        return self.with_entries([*self.entries, entry])

    def remove(self, entry_id: str) -> PersonSheet:
        return self.with_entries(item for item in self.entries if item.entry_id != entry_id)


def sort_entries(entries: Iterable[TimeEntry]) -> tuple[TimeEntry, ...]:
    """By day, night lines after the day's lines; stable for lines of the same day."""
    return tuple(sorted(entries, key=lambda item: (item.day, item.is_night)))
