"""Import of the old Excel timesheets (« Fiche Heures 2026.xlsx »), read only.

Each person's worksheet holds a name in C2, the carried-over overtime in E2, the
vacation days in E4, then blocks: a « Semaine N » row, the week's lines (date, site
reference, description, hours), a « Total » row and the running balance. Lines were
typed by hand, so the import repairs what it can and marks every repair with the reason
(``TimeEntry.issue``), which the ledger lists as a point to check:

* a date of the wrong year, or typed as text (``12,01,26``, ``13.0126``), is put back
  in its week; an impossible date (``31.09.2026``) goes to the previous line's day;
* hours typed as text are read, or set to 0 when they are not a number (``ABS``);
* several numbers in one cell (``5031 / 4952 /5034``) keep the first one;
* the airport nights written as ``30.06.26 (jour)`` / ``(nuit)`` lines with
  ``de 19h30 à 20h`` become one night line when their times follow each other;
* leave, public holiday, sickness and overtime compensation become codes.

The old workbook is never written.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Final

from projectflow.core.heures.codes import EntryCode, code_info, fold, parse_code
from projectflow.core.heures.models import (
    HOUR_STEP,
    NightSpan,
    PersonSheet,
    TimeEntry,
    format_hours,
    round_hours,
)
from projectflow.core.heures.nights import night_problem
from projectflow.core.heures.weeks import monday_of
from projectflow.core.heures.workbook import (
    SKIPPED_SHEETS,
    is_legacy_sheet,
    read_cell_date,
    read_number,
    read_text,
)
from projectflow.core.planning.walltime import MINUTES_PER_DAY, MINUTES_PER_HOUR

_WEEK_ROW: Final = re.compile(r"^\s*semaine\s+(\d{1,2})\s*$", re.IGNORECASE)
_DIGITS: Final = re.compile(r"\d+")
_NUMBER_IN_CELL: Final = re.compile(r"\d{3,5}(?:-\d+)?")
_SHIFT: Final = re.compile(r"\((jour|nuit)\)", re.IGNORECASE)
_TIME: Final = re.compile(r"(\d{1,2})\s*[hH:]\s*\.?\s*(\d{0,2})")
_HOURS_LIMIT: Final = 24.0
_TWO_DIGIT_YEAR: Final = 100
_THREE_PARTS: Final = 3
_FOUR_DIGITS: Final = 4
_EVENING_FROM: Final = 18 * MINUTES_PER_HOUR
_MORNING_UNTIL: Final = 7 * MINUTES_PER_HOUR


@dataclass(frozen=True, slots=True)
class Fix:
    """One repair made while reading: the worksheet row and what was done."""

    row: int
    text: str


@dataclass(slots=True)
class ImportedSheet:
    sheet: PersonSheet
    skipped: list[str] = field(default_factory=list)
    """Rows left out, with the reason (shown in the preview)."""
    fixes: list[Fix] = field(default_factory=list)
    """Repairs made by rule (dates put back in their week, hours shared...)."""

    @property
    def issues(self) -> int:
        return sum(1 for entry in self.sheet.entries if entry.issue)


@dataclass(slots=True)
class _RawLine:
    row: int
    day: date | None
    date_text: str
    reference: str
    description: str
    hours: float
    hours_text: str
    shift: str
    """``jour`` / ``nuit`` when the date cell (or the start of the description) says so."""
    issues: list[str] = field(default_factory=list)
    """What is still doubtful: the line is marked « à vérifier »."""
    fixes: list[str] = field(default_factory=list)
    """Repairs made by rule, for the report only."""


def import_workbook(path: Path) -> list[ImportedSheet]:
    """Read every person's worksheet of the old timesheet workbook at ``path``."""
    from openpyxl import load_workbook  # noqa: PLC0415

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheets: list[ImportedSheet] = []
        for worksheet in workbook.worksheets:
            if fold(worksheet.title) in SKIPPED_SHEETS:
                continue
            rows = [list(row) for row in worksheet.iter_rows(values_only=True)]
            if not _is_legacy_sheet(rows):
                continue
            sheets.append(import_sheet(worksheet.title, rows))
        return sheets
    finally:
        workbook.close()


_is_legacy_sheet = is_legacy_sheet


def _at(row: Sequence[Any], column: int) -> Any:  # noqa: ANN401
    return row[column] if column < len(row) else None


def import_sheet(name: str, rows: Sequence[Sequence[Any]]) -> ImportedSheet:
    """Read one person's worksheet (its rows as values)."""
    full_name = read_text(_at(rows[1], 2)) if len(rows) > 1 else ""
    hs_report = read_number(_at(rows[1], 4)) if len(rows) > 1 else None
    vacation = _leading_number(read_text(_at(rows[3], 4))) if len(rows) > 3 else None  # noqa: PLR2004
    skipped: list[str] = []
    entries: list[TimeEntry] = []
    fixes: list[Fix] = []
    for block in parse_blocks(rows):
        entries.extend(_block_entries(block))
        fixes.extend(Fix(line.row, text) for line in block.lines for text in line.fixes)
    sheet = PersonSheet(
        sheet_name=name,
        full_name=full_name.title() if full_name.isupper() else full_name,
        hs_report=round_hours(hs_report or 0.0),
        vacation_days=vacation or 0.0,
    ).with_entries(entries)
    return ImportedSheet(sheet=sheet, skipped=skipped, fixes=fixes)


def _leading_number(text: str) -> float | None:
    match = re.match(r"^\s*(\d+(?:[.,]\d+)?)", text)
    return float(match[1].replace(",", ".")) if match else None


# -- blocks -----------------------------------------------------------------------


@dataclass(slots=True)
class _Block:
    number: int
    lines: list[_RawLine]
    header_row: int = 0
    total_row: int = 0
    """Row of the block's « Total » (0 when missing): lines live between the two."""
    monday: date | None = None


def parse_blocks(rows: Sequence[Sequence[Any]]) -> list[_Block]:
    """Read the week blocks of a sheet, each line placed on its day (module doc)."""
    blocks = list(_blocks(rows))
    expected: date | None = None
    year = _sheet_year(rows)
    for block in blocks:
        monday = _block_monday(block, expected, year)
        block.monday = monday
        anchors = [_anchor(line, monday) for line in block.lines]
        previous: date | None = None
        for index, line in enumerate(block.lines):
            upcoming = next((day for day in anchors[index + 1 :] if day is not None), None)
            previous = _place(line, monday, previous, upcoming)
        expected = monday + timedelta(days=7)
    return blocks


def _blocks(rows: Sequence[Sequence[Any]]) -> Iterable[_Block]:
    current: _Block | None = None
    for index, row in enumerate(rows, start=1):
        first = _at(row, 0)
        week = _WEEK_ROW.match(read_text(first)) if isinstance(first, str) else None
        if week is not None:
            if current is not None:
                yield current
            current = _Block(int(week[1]), [], header_row=index)
            continue
        if current is None:
            continue
        if fold(read_text(_at(row, 2))) == "total" and not current.total_row:
            current.total_row = index
            continue
        line = _raw_line(index, row)
        if line is not None:
            current.lines.append(line)
    if current is not None:
        yield current


def _raw_line(index: int, row: Sequence[Any]) -> _RawLine | None:
    first, reference, description, hours = (_at(row, column) for column in range(4))
    reference_text = read_text(reference)
    description_text = read_text(description)
    if fold(reference_text) == "x" or fold(description_text) in {"total", "description"}:
        return None
    if _WEEK_ROW.match(description_text) and not read_text(hours):
        return None
    hours_text = read_text(hours)
    if not (reference_text or description_text or hours_text):
        return None
    value = read_number(hours)
    issues: list[str] = []
    fixes: list[str] = []
    if value is None and hours_text:
        description_text = _join(description_text, hours_text)
        if fold(hours_text).startswith("abs") and not reference_text:
            # « ABS », « ABS DECES GRAND PERE » typed as hours: an absence, 0 h.
            reference_text = "ABSENT"
            fixes.append(f"Heures « {hours_text} » : absence (ABSENT, 0 h), texte en description")
        else:
            fixes.append(f"Heures « {hours_text} » : texte reporté en description, 0 h")
    elif value is not None and not 0 <= value <= _HOURS_LIMIT:
        issues.append(f"Heures « {hours_text} » hors limites, mises à 0")
        value = None
    elif isinstance(hours, str):
        fixes.append(f"Heures « {hours_text} » saisies en texte, converties en nombre")
    day, date_text, shift = _read_legacy_date(first)
    if not shift:
        marked = _SHIFT.match(description_text)
        shift = marked[1].casefold() if marked else ""
    return _RawLine(
        row=index,
        day=day,
        date_text=date_text,
        reference=reference_text,
        description=description_text,
        hours=round_hours(value or 0.0),
        hours_text=hours_text,
        shift=shift,
        issues=issues,
        fixes=fixes,
    )


def _read_legacy_date(value: object) -> tuple[date | None, str, str]:
    """Date, typed text and night marker of column A (a serial number is a date too)."""
    found = read_cell_date(value)
    if found is not None:
        return found, "", ""
    text = read_text(value)
    if not text:
        return None, "", ""
    shift_match = _SHIFT.search(text)
    shift = shift_match[1].casefold() if shift_match else ""
    return None, text, shift


def _text_parts(text: str) -> tuple[int, int, int | None] | None:
    """Day, month and year (None when not typed) of ``12,01,26`` / ``13.0126``..."""
    parts = _DIGITS.findall(_SHIFT.sub("", text))
    if len(parts) == 2 and len(parts[1]) == _FOUR_DIGITS:  # noqa: PLR2004
        parts = [parts[0], parts[1][:2], parts[1][2:]]
    if len(parts) < 2:  # noqa: PLR2004
        return None
    year = int(parts[2]) if len(parts) >= _THREE_PARTS else None
    return int(parts[0]), int(parts[1]), year


def _text_date(text: str, monday: date) -> date | None:
    """``12,01,26`` / ``13.0126`` / ``30.06.26 (nuit)`` read in the week of ``monday``."""
    parts = _text_parts(text)
    if parts is None:
        return None
    day, month, typed_year = parts
    year = typed_year if typed_year is not None else monday.year
    if year < _TWO_DIGIT_YEAR:
        year += 2000
    found = _valid(year, month, day)
    if found is not None and monday_of(found) == monday:
        return found
    return _in_week(monday, month, day)


def _valid(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _in_week(monday: date, month: int, day: int) -> date | None:
    for offset in range(7):
        candidate = monday + timedelta(days=offset)
        if (candidate.month, candidate.day) == (month, day):
            return candidate
    return None


def _sheet_year(rows: Sequence[Sequence[Any]]) -> int:
    """Year most of the sheet's typed dates fall in."""
    years: dict[int, int] = {}
    for row in rows:
        value = _at(row, 0)
        found = read_cell_date(value)
        if found is not None:
            years[found.year] = years.get(found.year, 0) + 1
    return max(years, key=lambda year: years[year]) if years else date.today().year


def _block_monday(block: _Block, expected: date | None, year: int) -> date:
    """Monday of the block's week.

    The blocks follow each other week after week, so the week after the previous block
    wins when its number matches: the typed dates are often of the wrong year (copied
    from the template). Otherwise the week of that number closest to the block's dates.
    """
    if expected is not None and expected.isocalendar().week == block.number:
        return expected
    candidates: list[date] = []
    for candidate_year in (year - 1, year, year + 1):
        try:
            candidates.append(date.fromisocalendar(candidate_year, block.number, 1))
        except ValueError:
            continue
    if not candidates:
        return expected or date(year, 1, 1)
    anchor = expected or date(year, 1, 1)
    votes = {
        monday: sum(1 for line in block.lines if line.day and monday_of(line.day) == monday)
        for monday in candidates
    }
    return max(candidates, key=lambda monday: (votes[monday], -abs((monday - anchor).days)))


def _block_entries(block: _Block) -> list[TimeEntry]:
    return [entry for entry, _rows in block_entries_with_rows(block)]


def block_entries_with_rows(block: _Block) -> list[tuple[TimeEntry, list[int]]]:
    """Return the block's lines, each with the worksheet rows it was read from."""
    nights = _merge_nights(block.lines)
    found: list[tuple[TimeEntry, list[int]]] = []
    for line in block.lines:
        if line in nights.consumed:
            continue
        found.extend((entry, [line.row]) for entry in _entries(line))
    found.extend(zip(nights.entries, nights.rows, strict=True))
    return found


def _anchor(line: _RawLine, monday: date) -> date | None:
    """Return the line's own date when right (a day of the block's week), else None."""
    if line.day is not None:
        return line.day if monday_of(line.day) == monday else None
    if line.date_text:
        return _text_date(line.date_text, monday)
    return None


def _guess(
    monday: date,
    typed: tuple[int, int] | None,
    low: date | None,
    high: date | None,
    weekday: int | None = None,
) -> date:
    """Return the day a mistyped date meant, from the order of the lines.

    The lines are written day after day: the day lies between the line above (``low``)
    and the next line with a right date (``high``). Among those days, the one with the
    typed day and month (a wrong year), else the typed day of the month (a wrong month:
    05.01 under 04.02 is 05.02), else the typed weekday (a whole week typed a week off),
    else the day of the line above.
    """
    first = low or monday
    last = high or monday + timedelta(days=6)
    last = max(last, first)
    days = [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
    days = [day for day in days if monday_of(day) == monday] or [first]
    if typed is not None:
        day_of_month, month = typed
        for match in (
            lambda d: (d.day, d.month) == (day_of_month, month),
            lambda d: d.day == day_of_month,
        ):
            found = next((day for day in days if match(day)), None)
            if found is not None:
                return found
    if weekday is not None:
        found = next((day for day in days if day.weekday() == weekday), None)
        if found is not None:
            return found
    return days[0]


def _place(
    line: _RawLine, monday: date, previous: date | None, upcoming: date | None
) -> date | None:
    """Put ``line`` on a day of its block's week: the week and the order of lines count."""
    week = monday.isocalendar().week
    if line.day is not None:
        if monday_of(line.day) != monday:
            fixed = _guess(
                monday,
                (line.day.day, line.day.month),
                previous,
                upcoming,
                weekday=line.day.weekday(),
            )
            line.fixes.append(
                f"Date {line.day:%d.%m.%Y} hors de la semaine {week}, "
                f"corrigée en {fixed:%d.%m.%Y} d'après l'ordre des lignes"
            )
            line.day = fixed
        return line.day
    if line.date_text:
        found = _text_date(line.date_text, monday)
        if found is not None:
            if not line.shift:
                line.fixes.append(f"Date « {line.date_text} » en texte, convertie")
            line.day = found
            return found
        parts = _text_parts(line.date_text)
        fixed = _guess(monday, parts[:2] if parts else None, previous, upcoming)
        line.fixes.append(
            f"Date « {line.date_text} » impossible, corrigée en {fixed:%d.%m.%Y} "
            "d'après l'ordre des lignes"
        )
        line.day = fixed
        return fixed
    line.day = previous or monday
    if previous is None:
        line.fixes.append(f"Ligne sans date, rangée au lundi {monday:%d.%m.%Y}")
    return line.day


# -- lines ------------------------------------------------------------------------


def split_hours(hours: float, parts: int) -> list[float]:
    """Share ``hours`` equally, to the quarter hour; the first parts take the rest."""
    quarters = round(hours / HOUR_STEP)
    base, rest = divmod(quarters, parts)
    return [(base + (1 if index < rest else 0)) * HOUR_STEP for index in range(parts)]


def project_numbers(reference: str) -> list[str]:
    """Every project number written in a reference cell (``5031 / 4952 /5034``)."""
    numbers: list[str] = _NUMBER_IN_CELL.findall(reference)
    return list(dict.fromkeys(numbers))


def _entries(line: _RawLine) -> list[TimeEntry]:
    if line.day is None:
        return []
    code = _line_code(line.reference, line.description)
    issues = list(line.issues)
    numbers: list[str] = []
    designation = line.description
    if code is None:
        numbers = project_numbers(line.reference)
        if not numbers and parse_code(line.description) is EntryCode.ATELIER:
            code, designation = EntryCode.ATELIER, ""
        elif not numbers and line.reference:
            designation = _join(line.reference, line.description)
    if code is not None and _is_default_designation(code, designation):
        designation = ""
    if line.shift and not issues:
        issues.append("Ligne de nuit à vérifier (horaire non reconstitué)")
    if len(numbers) > 1:
        shares = split_hours(line.hours, len(numbers))
        line.fixes.append(
            f"Plusieurs n° « {line.reference} » : "
            + ", ".join(f"{n} {format_hours(h)} h" for n, h in zip(numbers, shares, strict=True))
        )
    else:
        shares = [line.hours]
    return [
        TimeEntry(
            day=line.day,
            project=number,
            code=code,
            designation=designation,
            hours=share,
            issue=" · ".join(issues),
        )
        for number, share in zip(numbers or [""], shares, strict=True)
    ]


def _join(*parts: str) -> str:
    return " — ".join(part for part in parts if part)


def _line_code(reference: str, description: str) -> EntryCode | None:
    ref, desc = fold(reference), fold(description)
    code = parse_code(reference)
    if code is None and not _NUMBER_IN_CELL.search(reference) and not reference:
        described = parse_code(description)
        if described in {EntryCode.FERIE, EntryCode.CONGE}:
            code = described
    if code is None and ref not in {"absent", "abs"}:
        return code
    if "carence" in desc:
        return EntryCode.CARENCE
    if "malad" in desc or "accident" in desc:
        return EntryCode.MALADIE
    if desc in {"hs", "abs hs"} or "compens" in desc or "heures supp" in desc:
        return EntryCode.COMPENSATION_HS
    if "ferie" in desc or desc in {"paques", "ascension", "pentecote", "nouvel an", "noel"}:
        return EntryCode.FERIE
    return code if code is not None else EntryCode.ABSENT


_USUAL_WORDS: Final[dict[EntryCode, frozenset[str]]] = {
    EntryCode.CONGE: frozenset({"vacances", "conge"}),
    EntryCode.FERIE: frozenset({"ferie", "ferier"}),
    EntryCode.MALADIE: frozenset({"maladie", "malade"}),
    EntryCode.CARENCE: frozenset({"maladie jour de carence", "jour de carence"}),
    EntryCode.COMPENSATION_HS: frozenset({"hs", "a compenser"}),
    EntryCode.ABSENT: frozenset({"abs", "absent"}),
    EntryCode.ATELIER: frozenset({"atelier"}),
}
"""What the old sheets write in the description of a code: no designation of its own."""


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", fold(text)).split())


def _is_default_designation(code: EntryCode, designation: str) -> bool:
    info = code_info(code)
    text = _plain(designation)
    usual = {_plain(info.designation), _plain(info.label), _plain(code.value)}
    return not text or text in usual | _USUAL_WORDS[code]


# -- nights -----------------------------------------------------------------------


@dataclass(slots=True)
class _Nights:
    entries: list[TimeEntry] = field(default_factory=list)
    consumed: list[_RawLine] = field(default_factory=list)
    rows: list[list[int]] = field(default_factory=list)
    """Worksheet rows of each night of ``entries``."""


def _times(description: str) -> tuple[int, int] | None:
    found = _TIME.findall(description)
    if len(found) < 2:  # noqa: PLR2004
        return None
    (h1, m1), (h2, m2) = found[0], found[1]
    return int(h1) * 60 + int(m1 or 0), int(h2) * 60 + int(m2 or 0)


def _merge_nights(lines: Sequence[_RawLine]) -> _Nights:
    """One night per run of ``(jour)``/``(nuit)`` lines whose times follow each other."""
    result = _Nights()
    run: list[tuple[_RawLine, int, int]] = []
    for line in lines:
        times = _times(line.description) if line.shift else None
        if line.shift and times is not None and line.day is not None:
            start, end = times
            evening = run[0][0].day if run else line.day
            if evening is None:
                continue
            offset = (line.day - evening).days * MINUTES_PER_DAY
            start, end = start + offset, end + offset
            if end <= start:
                end += MINUTES_PER_DAY
            if run and start != run[-1][2]:
                _close_run(run, result)
                run = []
                start, end = times
                if end <= start:
                    end += MINUTES_PER_DAY
            run.append((line, start, end))
            continue
        if run:
            _close_run(run, result)
            run = []
    if run:
        _close_run(run, result)
    return result


def _close_run(run: list[tuple[_RawLine, int, int]], result: _Nights) -> None:
    first = run[0][0]
    if first.day is None or run[0][1] < _EVENING_FROM:
        return
    start, end = run[0][1], run[-1][2]
    hours = round_hours(sum(line.hours for line, _s, _e in run))
    pause = max(end - start - round(hours * MINUTES_PER_HOUR), 0)
    night = NightSpan(start=start, end=end, pause=pause)
    if night_problem(first.day, night) is not None or end % MINUTES_PER_DAY > _MORNING_UNTIL + 60:
        return
    references = {line.reference for line, _s, _e in run}
    issues: list[str] = []
    numbers = project_numbers(first.reference)
    project = numbers[0] if len(references) == 1 and len(numbers) == 1 else ""
    if not project:
        issues.append("Nuit sur plusieurs n° : à vérifier")
    first.fixes.append(
        f"Nuit reconstituée depuis {len(run)} lignes « (jour)/(nuit) » : "
        f"{format_hours(hours)} h, pause {pause} min"
    )
    result.entries.append(
        TimeEntry(
            day=first.day,
            project=project,
            hours=hours,
            night=night,
            issue=" · ".join(issues),
        )
    )
    result.consumed.extend(line for line, _s, _e in run)
    result.rows.append([line.row for line, _s, _e in run])
