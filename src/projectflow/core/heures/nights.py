"""Night lines of a timesheet: the planning's night rules and the 8 h rest around them.

A night follows ``core.planning.night``: it starts Monday to Thursday evening between
18:00 and 06:00 and ends by 06:30 the next morning. The person rests 8 h before its
start and after its end. That rest is never paid and never added to the total: it only
limits the day work around the night. The usual case, worked in the morning until 11:30
then back at 19:30, fits exactly.

Day work is counted on the usual hours (06:30-12:00, 13:00-16:30, Friday until 12:00):
the sheet has no times for day lines, so the hours a day allows are the usual hours
left outside the rests.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from projectflow.core.heures.models import NightSpan, TimeEntry, format_hours, round_hours
from projectflow.core.planning.calendar import DEFAULT_WORK_WEEK, WorkPeriod
from projectflow.core.planning.night import (
    MIN_REST_MINUTES,
    NIGHT_EARLIEST_START,
    night_error,
)
from projectflow.core.planning.walltime import MINUTES_PER_DAY, MINUTES_PER_HOUR, format_hhmm

EVENING_END: Final = 20 * MINUTES_PER_HOUR
"""Minutes of a night before 20:00 count as evening (« soir »), as in the old sheets."""
PAUSE_STEP: Final = 15


@dataclass(frozen=True, slots=True)
class NightSplit:
    evening: float
    night: float


@dataclass(frozen=True, slots=True)
class DayWindow:
    """Usual hours of ``day`` left between the rests of the nights around it."""

    day: date
    earliest: int
    """Day work may start at this minute (the end of the previous night's rest)."""
    latest: int
    """Day work must end by this minute (the start of the evening's night rest)."""
    hours: float
    """Usual hours left between ``earliest`` and ``latest``."""
    usual: float
    """Usual hours of the day, rests ignored."""

    @property
    def limited(self) -> bool:
        return self.hours < self.usual


def night_problem(day: date, night: NightSpan) -> str | None:
    """Why ``night`` is not a valid night of ``day``'s evening, None when it is."""
    start, end = night.wall_span(day)
    error = night_error(start, end)
    if error is not None:
        return error
    if night.pause < 0 or night.pause >= night.elapsed:
        return "La pause doit être plus courte que la nuit"
    return None


def split_night(night: NightSpan) -> NightSplit:
    """Evening part (before 20:00) and night part; the pause comes off the night part."""
    evening_minutes = max(min(night.end, EVENING_END) - night.start, 0)
    evening = round_hours(evening_minutes / MINUTES_PER_HOUR)
    return NightSplit(evening=evening, night=round_hours(max(night.hours - evening, 0.0)))


def night_text(night: NightSpan) -> str:
    """``19:30 → 03:30 · pause 1:00``."""
    text = f"{_clock(night.start)} \N{EN DASH} {_clock(night.end)}"
    if night.pause:
        text += f" · pause {night.pause // MINUTES_PER_HOUR}:{night.pause % MINUTES_PER_HOUR:02d}"
    return text


def _clock(minutes: int) -> str:
    return format_hhmm(minutes % MINUTES_PER_DAY)


def rest_before(night: NightSpan) -> int:
    """Minute of the evening's day from which the person rests before the night."""
    return night.start - MIN_REST_MINUTES


def rest_after(night: NightSpan) -> int:
    """Minute of the next day until which the person rests after the night."""
    return night.end + MIN_REST_MINUTES - MINUTES_PER_DAY


def usual_periods(day: date) -> tuple[WorkPeriod, ...]:
    return tuple(DEFAULT_WORK_WEEK.get(day.weekday(), ()))


def _hours_between(periods: Iterable[WorkPeriod], earliest: int, latest: int) -> float:
    minutes = sum(max(min(end, latest) - max(start, earliest), 0) for start, end in periods)
    return round_hours(minutes / MINUTES_PER_HOUR)


def day_window(day: date, entries: Iterable[TimeEntry]) -> DayWindow:
    """Usual hours ``day`` allows around the nights of the evening before and of its own."""
    earliest, latest = 0, MINUTES_PER_DAY
    previous = day - timedelta(days=1)
    for entry in entries:
        if entry.night is None:
            continue
        if entry.day == previous:
            earliest = max(earliest, rest_after(entry.night))
        elif entry.day == day:
            latest = min(latest, rest_before(entry.night))
    periods = usual_periods(day)
    usual = _hours_between(periods, 0, MINUTES_PER_DAY)
    return DayWindow(
        day=day,
        earliest=earliest,
        latest=latest,
        hours=_hours_between(periods, earliest, latest),
        usual=usual,
    )


def rest_before_text(night: NightSpan) -> str:
    return (
        f"Repos 8 h avant la nuit : {_clock(rest_before(night))} "
        f"\N{EN DASH} {_clock(night.start)} · non payé"
    )


def rest_after_text(day: date, night: NightSpan) -> str:
    following = day + timedelta(days=1)
    return (
        f"Repos 8 h après : jusqu'au {_weekday(following)} {following:%d.%m} "
        f"à {_clock(rest_after(night))} · non payé"
    )


def overflow_text(window: DayWindow, worked: float) -> str:
    """``Travail de jour dans le repos : 5.5 h saisies, 5 h possibles avant 11:30``."""
    limit = (
        f"avant {_clock(window.latest)}"
        if window.latest < MINUTES_PER_DAY
        else f"après {_clock(window.earliest)}"
    )
    return (
        f"Travail de jour dans le repos : {format_hours(worked)} h saisies, "
        f"{format_hours(window.hours)} h possibles {limit}"
    )


def default_night(day: date) -> NightSpan:
    """Return the usual night: 19:30 to 03:30 with a 1 h pause."""
    del day
    return NightSpan(start=19 * MINUTES_PER_HOUR + 30, end=MINUTES_PER_DAY + 3 * 60 + 30, pause=60)


def night_from_clock(start: int, end: int, pause: int) -> NightSpan:
    """Night from clock minutes: an end at or before the start is on the next morning.

    A start after midnight (00:00-06:00) is still the previous evening's night.
    """
    if start < NIGHT_EARLIEST_START:
        start += MINUTES_PER_DAY
    if end <= start % MINUTES_PER_DAY or start >= MINUTES_PER_DAY:
        end += MINUTES_PER_DAY
    if end <= start:
        end += MINUTES_PER_DAY
    return NightSpan(start=start, end=end, pause=pause)


_WEEKDAYS: Final = ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")


def _weekday(day: date) -> str:
    return _WEEKDAYS[day.weekday()]
