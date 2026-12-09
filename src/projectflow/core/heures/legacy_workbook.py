"""Reading and writing the Excel timesheet in its own layout (« Semaine N » blocks).

The worksheet stays the one people know: one block per week, a « Total » row, the HS
column. ProjectFlow reads it with the import's rules (``legacy_import``) and keeps,
for every line, the worksheet rows it comes from. Saving writes only those cells:

* a changed line rewrites columns A to D of its row (a night rewrites its first row,
  ``(nuit) de 19h30 à 03h30``, and empties the others);
* a removed line empties B to D of its rows, the date stays (an empty day of the week);
* a new line takes a free row of its week, the one already dated with its day first.

Totals, formulas, the HS column, headers and other worksheets are never written. A
week has the rows of its block (15 in the template): a full week is refused.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Final

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.legacy_import import block_entries_with_rows, parse_blocks
from projectflow.core.heures.models import NightSpan, PersonSheet, TimeEntry, format_hours
from projectflow.core.heures.weeks import monday_of
from projectflow.core.heures.workbook import (
    TimesheetError,
    read_cell_date,
    read_date,
    read_number,
    read_text,
)
from projectflow.core.planning.walltime import MINUTES_PER_DAY, MINUTES_PER_HOUR

MAX_ROWS: Final = 3000
READ_RANGE: Final = f"A1:E{MAX_ROWS}"
"""Read from A1: the used range may start lower, and rows must keep their numbers."""
ROW_ID: Final = "x"

Signature = frozenset[tuple[object, ...]]


@dataclass(frozen=True, slots=True)
class LegacyBlock:
    monday: date
    header_row: int
    total_row: int


@dataclass(slots=True)
class LegacyState:
    """A worksheet as last read or written: its lines and where they live."""

    sheet: PersonSheet
    rows: dict[str, list[int]] = field(default_factory=dict)
    """Rows of each line, by entry id."""
    blocks: list[LegacyBlock] = field(default_factory=list)
    cells: list[list[Any]] = field(default_factory=list)
    """Values A:E as read, row 1 first."""

    @property
    def signature(self) -> Signature:
        return signature(self.sheet.entries)


def signature(entries: Iterable[TimeEntry]) -> Signature:
    """Return the content of lines, ids left out: what a change elsewhere alters."""
    return frozenset((e.day, e.project, e.code, e.designation, e.hours, e.night) for e in entries)


def _cell(cells: Sequence[Sequence[Any]], row: int, column: int) -> Any:  # noqa: ANN401
    values = cells[row - 1] if 0 < row <= len(cells) else []
    return values[column] if column < len(values) else None


def read_state(name: str, cells: Sequence[Sequence[Any]]) -> LegacyState:
    """Read the person's worksheet (values A:E from A1) with the row of every line."""
    rows: dict[str, list[int]] = {}
    entries: list[TimeEntry] = []
    blocks: list[LegacyBlock] = []
    for block in parse_blocks(cells):
        if block.monday is not None:
            blocks.append(LegacyBlock(block.monday, block.header_row, block.total_row))
        found = block_entries_with_rows(block)
        multi = {tuple(r) for _e, r in found if sum(1 for _x, o in found if o == r) > 1}
        for index, (entry, entry_rows) in enumerate(found):
            entry_id = f"{ROW_ID}{entry_rows[0]}"
            if tuple(entry_rows) in multi:
                entry_id += f"-{index}"
            rows[entry_id] = list(entry_rows)
            entries.append(entry.with_changes(entry_id=entry_id))
    full_name = read_text(_cell(cells, 2, 2))
    sheet = PersonSheet(
        sheet_name=name,
        full_name=full_name.title() if full_name.isupper() else full_name,
        hs_report=read_number(_cell(cells, 2, 4)) or 0.0,
        vacation_days=_leading(read_text(_cell(cells, 4, 4))),
    ).with_entries(entries)
    return LegacyState(sheet=sheet, rows=rows, blocks=blocks, cells=[list(c) for c in cells])


def _leading(text: str) -> float:
    digits = ""
    for char in text.strip():
        if char.isdigit() or (char in ".," and digits):
            digits += "." if char == "," else char
        else:
            break
    try:
        return float(digits) if digits else 0.0
    except ValueError:
        return 0.0


# -- writing ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CellWrite:
    row: int
    first_column: str
    """``A`` for a whole line (or the date alone), ``B`` to keep the date."""
    values: list[Any]


def _clock(minutes: int) -> str:
    minutes %= MINUTES_PER_DAY
    return f"{minutes // MINUTES_PER_HOUR}h{minutes % MINUTES_PER_HOUR:02d}"


def _number(project: str) -> int | str:
    return int(project) if project.isdigit() else project


def _hours(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def _joined(*parts: str) -> str:
    return " — ".join(part for part in parts if part)


_CODE_CELLS: Final[dict[EntryCode, tuple[str, str]]] = {
    EntryCode.ATELIER: ("ATELIER", ""),
    EntryCode.CONGE: ("CONGE", ""),
    EntryCode.FERIE: ("FERIE", ""),
    EntryCode.ABSENT: ("ABSENT", ""),
    EntryCode.MALADIE: ("ABSENT", "MALADIE"),
    EntryCode.CARENCE: ("ABSENT", "MALADIE JOUR DE CARENCE"),
    EntryCode.COMPENSATION_HS: ("CONGE", "HS"),
}
"""Columns B and C of a code, as the old sheets write them (read back to the code)."""


def line_values(entry: TimeEntry) -> list[Any]:
    """Columns A to D of ``entry``: date, reference, description, hours."""
    stamp = datetime(entry.day.year, entry.day.month, entry.day.day)  # noqa: DTZ001
    if entry.code is not None:
        reference, marker = _CODE_CELLS[entry.code]
        description = entry.designation
        if marker and description:
            description = _joined(
                "Compensation HS" if entry.code is EntryCode.COMPENSATION_HS else marker,
                description,
            )
        else:
            description = description or marker
        return [stamp, reference, description or None, _hours(entry.hours)]
    if entry.night is not None:
        night: NightSpan = entry.night
        times = f"(nuit) de {_clock(night.start)} à {_clock(night.end)}"
        if night.pause:
            times += f", pause {format_hours(night.pause / MINUTES_PER_HOUR)} h"
        return [
            stamp,
            _number(entry.project) or None,
            _joined(times, entry.designation),
            _hours(entry.hours),
        ]
    return [
        stamp,
        _number(entry.project) if entry.project else None,
        entry.designation or None,
        _hours(entry.hours),
    ]


def _block_of(state: LegacyState, day: date) -> LegacyBlock | None:
    monday = monday_of(day)
    return next((block for block in state.blocks if block.monday == monday), None)


def _is_free(state: LegacyState, row: int) -> bool:
    return all(read_text(_cell(state.cells, row, column)) == "" for column in (1, 2, 3))


def _free_row(state: LegacyState, block: LegacyBlock, day: date, taken: set[int]) -> int:
    rows = [
        row
        for row in range(block.header_row + 1, block.total_row)
        if row not in taken and _is_free(state, row)
    ]

    def dated(row: int) -> date | None:
        return read_cell_date(_cell(state.cells, row, 0))

    same_day = [row for row in rows if dated(row) == day]
    undated = [row for row in rows if dated(row) is None]
    for candidates in (same_day, undated, rows):
        if candidates:
            return candidates[0]
    week = block.monday.isocalendar().week
    raise TimesheetError(
        f"La semaine {week} de la fiche Excel est pleine : ajoutez des lignes dans Excel "
        "(au-dessus du Total), puis rechargez."
    )


def plan_writes(state: LegacyState, sheet: PersonSheet) -> tuple[list[CellWrite], dict[int, str]]:
    """Return the cells to write so the worksheet holds ``sheet``, and new lines' rows."""
    old = {entry.entry_id: entry for entry in state.sheet.entries}
    new = {entry.entry_id: entry for entry in sheet.entries}
    writes: list[CellWrite] = []
    placed: dict[int, str] = {}
    taken: set[int] = set()
    for entry_id in old:
        if entry_id in new:
            continue
        for row in state.rows.get(entry_id, []):
            writes.append(CellWrite(row, "B", [None, None, None]))
            taken.add(row)
    for entry_id, entry in new.items():
        before = old.get(entry_id)
        if before is not None:
            if before == entry:
                continue
            rows = state.rows.get(entry_id, [])
            if sum(1 for other in state.rows.values() if other == rows) > 1:
                raise TimesheetError(
                    f"La ligne Excel {rows[0]} porte plusieurs n° : modifiez-la dans Excel."
                )
            if entry.day == before.day and rows:
                # The date of a line already in the sheet is never written again.
                writes.append(CellWrite(rows[0], "B", line_values(entry)[1:]))
                writes.extend(CellWrite(row, "B", [None, None, None]) for row in rows[1:])
                taken.update(rows)
                placed[rows[0]] = entry_id
                continue
            writes.extend(CellWrite(row, "B", [None, None, None]) for row in rows)
            taken.update(rows)
        block = _block_of(state, entry.day)
        if block is None or not block.total_row:
            week = entry.day.isocalendar().week
            raise TimesheetError(f"La semaine {week} n'existe pas dans la fiche Excel.")
        row = _free_row(state, block, entry.day, taken)
        taken.add(row)
        placed[row] = entry_id
        writes.append(CellWrite(row, "A", line_values(entry)))
    writes.extend(_text_dates(state, taken))
    return writes, placed


def _text_dates(state: LegacyState, taken: set[int]) -> list[CellWrite]:
    """Dates of lines kept as text (``07.12.2026``) made real dates again, same day only."""
    repairs: list[CellWrite] = []
    for entry in state.sheet.entries:
        rows = state.rows.get(entry.entry_id, [])
        if not rows or rows[0] in taken:
            continue
        value = _cell(state.cells, rows[0], 0)
        if isinstance(value, str) and read_date(value) == entry.day:
            stamp = datetime(entry.day.year, entry.day.month, entry.day.day)  # noqa: DTZ001
            repairs.append(CellWrite(rows[0], "A", [stamp]))
    return repairs


def renamed(state: LegacyState, before: LegacyState, placed: dict[int, str]) -> LegacyState:
    """``state`` read after a save, the lines keeping the ids the ledger knows them by."""
    rename = {
        f"{ROW_ID}{rows[0]}": entry_id
        for entry_id, rows in before.rows.items()
        if rows and not entry_id.startswith(ROW_ID)
    }
    rename.update({f"{ROW_ID}{row}": entry_id for row, entry_id in placed.items()})
    entries = [
        e.with_changes(entry_id=rename.get(e.entry_id, e.entry_id)) for e in state.sheet.entries
    ]
    rows = {rename.get(key, key): value for key, value in state.rows.items()}
    return LegacyState(
        sheet=state.sheet.with_entries(entries), rows=rows, blocks=state.blocks, cells=state.cells
    )
